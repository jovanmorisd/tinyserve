"""A Llama-architecture model written from scratch, plus the KV cache it reads and writes.

Module names match the Hugging Face checkpoint, so weights load without a rename table.
"""

import json
from dataclasses import dataclass
from pathlib import Path

import torch
import torch.nn.functional as F
from torch import nn


@dataclass
class ModelConfig:
    vocab_size: int
    hidden_size: int
    intermediate_size: int
    num_hidden_layers: int
    num_attention_heads: int
    num_key_value_heads: int
    head_dim: int
    rms_norm_eps: float
    rope_theta: float
    eos_token_ids: tuple[int, ...] = ()

    @classmethod
    def from_dict(cls, d: dict) -> "ModelConfig":
        if d.get("model_type") != "llama":
            raise ValueError(f"only llama models are supported, got {d.get('model_type')!r}")
        # Refuse what we do not implement: running anyway would give wrong text, not an error.
        rope = d.get("rope_parameters") or d.get("rope_scaling") or {}
        if rope.get("rope_type", "default") != "default":
            raise ValueError(f"rope scaling {rope['rope_type']!r} is not supported")
        if d.get("tie_word_embeddings") or d.get("attention_bias") or d.get("mlp_bias"):
            raise ValueError("tied embeddings and bias terms are not supported")
        eos = d.get("eos_token_id")
        return cls(
            vocab_size=d["vocab_size"],
            hidden_size=d["hidden_size"],
            intermediate_size=d["intermediate_size"],
            num_hidden_layers=d["num_hidden_layers"],
            num_attention_heads=d["num_attention_heads"],
            num_key_value_heads=d["num_key_value_heads"],
            head_dim=d.get("head_dim") or d["hidden_size"] // d["num_attention_heads"],
            rms_norm_eps=d["rms_norm_eps"],
            rope_theta=rope.get("rope_theta") or d["rope_theta"],
            eos_token_ids=tuple(eos) if isinstance(eos, list) else () if eos is None else (eos,),
        )


class KVCache:
    """One row per running request, allocated once at startup so it can never run out mid-request.

    shortcut: every row reserves max_len tokens even if the request is short,
    move to fixed-size pages (as vLLM does) when memory, not compute, limits the batch.
    """

    def __init__(self, cfg: ModelConfig, rows: int, max_len: int, device, dtype):
        shape = (cfg.num_hidden_layers, rows, cfg.num_key_value_heads, max_len, cfg.head_dim)
        self.k = torch.zeros(shape, device=device, dtype=dtype)
        self.v = torch.zeros(shape, device=device, dtype=dtype)
        self.rows, self.max_len = rows, max_len

    @staticmethod
    def bytes_needed(cfg: ModelConfig, rows: int, max_len: int, dtype) -> int:
        per_token = 2 * cfg.num_hidden_layers * cfg.num_key_value_heads * cfg.head_dim
        return per_token * rows * max_len * torch.finfo(dtype).bits // 8

    def move_row(self, src: int, dst: int, length: int) -> None:
        self.k[:, dst, :, :length] = self.k[:, src, :, :length]
        self.v[:, dst, :, :length] = self.v[:, src, :, :length]


class RMSNorm(nn.Module):
    def __init__(self, dim: int, eps: float):
        super().__init__()
        self.weight = nn.Parameter(torch.ones(dim))
        self.eps = eps

    def forward(self, x):
        # Squaring overflows FP16 above 256, so this step runs in FP32.
        h = x.float()
        h = h * torch.rsqrt(h.pow(2).mean(-1, keepdim=True) + self.eps)
        return self.weight * h.to(x.dtype)


def rotate(x, cos, sin):
    a, b = x.chunk(2, dim=-1)
    return x * cos + torch.cat((-b, a), dim=-1) * sin


class Attention(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.kv_heads, self.dim = cfg.num_key_value_heads, cfg.head_dim
        self.groups = cfg.num_attention_heads // cfg.num_key_value_heads
        q_out, kv_out = cfg.num_attention_heads * cfg.head_dim, self.kv_heads * cfg.head_dim
        self.q_proj = nn.Linear(cfg.hidden_size, q_out, bias=False)
        self.k_proj = nn.Linear(cfg.hidden_size, kv_out, bias=False)
        self.v_proj = nn.Linear(cfg.hidden_size, kv_out, bias=False)
        self.o_proj = nn.Linear(q_out, cfg.hidden_size, bias=False)

    def forward(self, x, cos, sin, mask, k_cache, v_cache, rows, pos):
        B, T, _ = x.shape
        q = rotate(self.q_proj(x).view(B, T, -1, self.dim), cos, sin)
        k = rotate(self.k_proj(x).view(B, T, self.kv_heads, self.dim), cos, sin)
        v = self.v_proj(x).view(B, T, self.kv_heads, self.dim)

        k_cache[rows, :, pos] = k
        v_cache[rows, :, pos] = v
        L = mask.shape[-1]

        # Several query heads share one KV head. Lining those queries up along the sequence
        # axis lets them read the same keys, instead of copying the keys once per query head.
        q = q.view(B, T, self.kv_heads, self.groups, self.dim).permute(0, 2, 3, 1, 4)
        q = q.reshape(B, self.kv_heads, self.groups * T, self.dim)
        out = F.scaled_dot_product_attention(q, k_cache[:, :, :L], v_cache[:, :, :L], mask)
        out = out.view(B, self.kv_heads, self.groups, T, self.dim).permute(0, 3, 1, 2, 4)
        return self.o_proj(out.reshape(B, T, -1))


class MLP(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.gate_proj = nn.Linear(cfg.hidden_size, cfg.intermediate_size, bias=False)
        self.up_proj = nn.Linear(cfg.hidden_size, cfg.intermediate_size, bias=False)
        self.down_proj = nn.Linear(cfg.intermediate_size, cfg.hidden_size, bias=False)

    def forward(self, x):
        return self.down_proj(F.silu(self.gate_proj(x)) * self.up_proj(x))


class Block(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.input_layernorm = RMSNorm(cfg.hidden_size, cfg.rms_norm_eps)
        self.self_attn = Attention(cfg)
        self.post_attention_layernorm = RMSNorm(cfg.hidden_size, cfg.rms_norm_eps)
        self.mlp = MLP(cfg)

    def forward(self, x, *attn_args):
        x = x + self.self_attn(self.input_layernorm(x), *attn_args)
        return x + self.mlp(self.post_attention_layernorm(x))


class Llama(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.cfg = cfg
        self.model = nn.ModuleDict(
            {
                "embed_tokens": nn.Embedding(cfg.vocab_size, cfg.hidden_size),
                "layers": nn.ModuleList(Block(cfg) for _ in range(cfg.num_hidden_layers)),
                "norm": RMSNorm(cfg.hidden_size, cfg.rms_norm_eps),
            }
        )
        self.lm_head = nn.Linear(cfg.hidden_size, cfg.vocab_size, bias=False)

    @torch.inference_mode()
    def forward(self, tokens, start, last, cache: KVCache, first_row: int, length: int):
        """Run tokens through the model and return the next-token logits of each row.

        tokens [B, T] go into cache rows first_row..first_row+B, starting at position start[b].
        last[b] is the index of row b's final real token, since shorter rows are padded.
        length is the longest row after this call, so attention skips the empty cache tail.
        """
        B, T = tokens.shape
        device = tokens.device
        pos = start[:, None] + torch.arange(T, device=device)
        # A token sees only positions up to its own. This one rule gives causal order and also
        # hides padding and leftovers from earlier requests, which always sit further right.
        mask = torch.arange(length, device=device) <= pos[:, :, None]
        groups = self.cfg.num_attention_heads // self.cfg.num_key_value_heads
        mask = mask[:, None].repeat(1, 1, groups, 1)

        x = self.model["embed_tokens"](tokens)
        dim = self.cfg.head_dim
        freq = self.cfg.rope_theta ** (-torch.arange(0, dim, 2, device=device).float() / dim)
        angle = (pos[:, :, None].float() * freq).repeat(1, 1, 2)[:, :, None]
        cos, sin = angle.cos().to(x.dtype), angle.sin().to(x.dtype)

        rows = torch.arange(B, device=device)[:, None]
        end = first_row + B
        for i, layer in enumerate(self.model["layers"]):
            k, v = cache.k[i, first_row:end], cache.v[i, first_row:end]
            x = layer(x, cos, sin, mask, k, v, rows, pos)
        x = x[torch.arange(B, device=device), last]
        return self.lm_head(self.model["norm"](x)).float()


class Int8Weight(nn.Module):
    """A weight matrix in 8 bits, half the size of FP16, with one FP16 scale per row.

    shortcut: rows are turned back into FP16 on every call, which costs speed,
    use a real int8 kernel if this becomes more than a small-GPU demo.
    """

    def __init__(self, rows: int, cols: int, embedding: bool):
        super().__init__()
        self.embedding = embedding
        self.register_buffer("weight", torch.empty(rows, cols, dtype=torch.int8))
        self.register_buffer("scale", torch.empty(rows, 1))

    @staticmethod
    def pack(w, dtype):
        scale = w.float().abs().amax(1, keepdim=True).clamp(min=1e-8) / 127
        return (w.float() / scale).round().to(torch.int8), scale.to(dtype)

    def forward(self, x):
        if self.embedding:
            return self.weight[x] * self.scale[x]
        return F.linear(x, self.weight.to(x.dtype).mul_(self.scale))  # in place: half the memory


def load_model(path: str | Path, device, dtype, int8: bool = False) -> Llama:
    """Load a checkpoint folder one tensor at a time, so RAM never holds a second full copy."""
    from safetensors import safe_open

    path = Path(path)
    cfg = ModelConfig.from_dict(json.loads((path / "config.json").read_text(encoding="utf-8")))
    with torch.device("meta"):
        model = Llama(cfg)
        for name, m in list(model.named_modules()) if int8 else []:
            if isinstance(m, nn.Linear | nn.Embedding):
                parent, _, child = name.rpartition(".")
                small = Int8Weight(*m.weight.shape, embedding=isinstance(m, nn.Embedding))
                model.get_submodule(parent).add_module(child, small)
    state = {}
    for file in sorted(path.glob("*.safetensors")):
        with safe_open(file, framework="pt") as f:
            for name in f.keys():  # noqa: SIM118 (safe_open is not a dict)
                w = f.get_tensor(name)
                if int8 and w.dim() == 2:  # packed on the CPU, as the GPU has no room to spare
                    w, scale = Int8Weight.pack(w, dtype)
                    state[name.removesuffix("weight") + "scale"] = scale.to(device)
                    state[name] = w.to(device)
                else:
                    state[name] = w.to(device=device, dtype=dtype)
    model.load_state_dict(state, assign=True)  # strict: a missing or extra weight is an error
    return model.eval()
