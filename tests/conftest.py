import pytest
import torch
from transformers import LlamaConfig, LlamaForCausalLM

from tinyserve.model import load_model


@pytest.fixture(scope="session")
def checkpoint(tmp_path_factory):
    """A tiny random Llama with MiniCPM5's shape quirks: few KV heads and a set head_dim."""
    torch.manual_seed(0)
    hf = LlamaForCausalLM(
        LlamaConfig(
            vocab_size=300,
            hidden_size=64,
            intermediate_size=128,
            num_hidden_layers=3,
            num_attention_heads=8,
            num_key_value_heads=2,
            head_dim=16,
            max_position_embeddings=512,
            rope_theta=5_000_000.0,
            tie_word_embeddings=False,
            bos_token_id=0,
            eos_token_id=1,
        )
    ).eval()
    path = tmp_path_factory.mktemp("model")
    hf.save_pretrained(path)
    return path, hf


@pytest.fixture(scope="session")
def model(checkpoint):
    return load_model(checkpoint[0], "cpu", torch.float32)
