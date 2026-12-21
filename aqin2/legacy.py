"""The 1.0 modules import their siblings as top-level modules."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
scripts = str(ROOT / "scripts")
sys.path.insert(0, scripts)
try:
    import adaptation
    import auto_templates
    import content_evidence as evidence
    import narration_edit_map as narration
    import pack_layout
    import color_management
    import audiolib
    import mix_recipe
    import music_policy
    import export_project
    import verify_delivery
    from build_macro_project import bind_authored_block, scene_parts
    from adapt_project import frame_of
    from source_registry import digest
finally:
    sys.path.remove(scripts)
