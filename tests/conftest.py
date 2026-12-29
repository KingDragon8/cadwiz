"""No test may call a paid AI service (founder ruling, 2026-10-06)."""
from ai_freecad_core.ai.spend_guard import install_egress_guard

install_egress_guard()
