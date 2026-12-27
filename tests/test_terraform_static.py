"""Static checks that Terraform defaults stay Free F0, UK South, and opt-in."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "infra" / "terraform" / "modules" / "ai_search"
EXAMPLE = ROOT / "infra" / "terraform" / "examples" / "free_f0"


def test_module_defaults_to_free_uksouth_and_disabled() -> None:
    variables = (MODULE / "variables.tf").read_text(encoding="utf-8")
    main = (MODULE / "main.tf").read_text(encoding="utf-8")
    assert 'default     = "uksouth"' in variables
    assert 'default     = "free"' in variables
    assert "default     = false" in variables
    assert "enable_ai_search" in variables
    assert "Semantic ranker requires Basic or higher" in main
    assert "£0" in main
    assert "£56.21" in main


def test_example_is_opt_in_free_f0() -> None:
    main = (EXAMPLE / "main.tf").read_text(encoding="utf-8")
    variables = (EXAMPLE / "variables.tf").read_text(encoding="utf-8")
    assert 'sku                          = "free"' in main
    assert "enable_semantic_ranker       = false" in main
    assert "default     = false" in variables
    assert 'default     = "uksouth"' in variables
