"""
LibreLane plugin: extend the tile's Metal4 power stripes over the IHP SRAM
macros (see odb_stripes.py for what the step does and why).

Based on TinyTapeout/ttihp-cmos5l-sram-example (Apache-2.0) and
Ken Pettit's librelane_plugin_prism_pdn.py.
"""
import os
from decimal import Decimal

from librelane.config import Variable
from librelane.steps import Step
from librelane.steps.odb import OdbpyStep

HERE = os.path.dirname(os.path.abspath(__file__))


@Step.factory.register()
class ExtendPowerStripes(OdbpyStep):
    id = "Project.ExtendPowerStripes"
    name = "Extend Power Stripes Over the IHP SRAM"

    config_vars = [
        Variable(
            "EXTEND_STRIPES_LAYER",
            str,
            "The tile's vertical single-layer PDN layer, which is also the layer of the IHP SRAM's power columns.",
            default="Metal4",
        ),
        Variable(
            "EXTEND_STRIPES_CLEARANCE",
            Decimal,
            "Spacing kept between a drawn stripe and the tile's signal pins on the stripe layer.",
            units="µm",
            default=Decimal("0.24"),
        ),
        Variable(
            "EXTEND_STRIPES_PIN_FACE_MARGIN",
            Decimal,
            "No rail via stack within this distance of a macro edge that carries pins.",
            units="µm",
            default=Decimal("3"),
        ),
        Variable(
            "EXTEND_STRIPES_SRAM_ARRAY_EVERY_OTHER",
            bool,
            "Add a VPWR/VGND stripe pair on every other available bit-cell array pair position.",
            default=False,
        ),
    ]

    def get_script_path(self):
        return os.path.join(HERE, "odb_stripes.py")

    def get_command(self):
        cmd = super().get_command() + [
            "--layer",
            self.config["EXTEND_STRIPES_LAYER"],
            "--clearance",
            str(self.config["EXTEND_STRIPES_CLEARANCE"]),
            "--pin-face-margin",
            str(self.config["EXTEND_STRIPES_PIN_FACE_MARGIN"]),
        ]
        if self.config["EXTEND_STRIPES_SRAM_ARRAY_EVERY_OTHER"]:
            cmd += ["--sram-array-every-other"]
        return cmd
