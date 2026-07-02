import os
import sys

_medieval_yaml_dir = os.path.join(os.path.dirname(__file__), "..")
_world_specific_code_dir = os.path.join(_medieval_yaml_dir, "..")
_my_may_dir = os.path.join(_world_specific_code_dir, "..")
_may2_dir = os.path.join(_my_may_dir, "..")

sys.path.insert(0, os.path.join(_may2_dir, "MAY"))
sys.path.insert(0, _my_may_dir)
sys.path.insert(0, _medieval_yaml_dir)
