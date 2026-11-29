"""PyTPS icon: a generic medical linear accelerator (gantry, head, beam) over a patient on the couch. Own drawing.

Run from the repository: python tools/make_icon.py  (writes pytps/resources/pytps.png and pytps.ico; needs Pillow)."""
import sys
from PIL import Image, ImageDraw

S = 1024
NAVY, LIGHT, MID, WHITE = (22, 61, 115), (226, 232, 241), (176, 190, 210), (255, 255, 255)
ORANGE, RED, PATIENT = (255, 188, 92), (225, 45, 57), (196, 214, 236)

img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((24, 24, S - 24, S - 24), radius=190, fill=NAVY)

# beam: from the collimator down to the patient (drawn first, under the head)
beam = Image.new("RGBA", (S, S), (0, 0, 0, 0))
ImageDraw.Draw(beam).polygon([(372, 470), (452, 470), (560, 690), (264, 690)], fill=ORANGE + (235,))
img.alpha_composite(beam)

# gantry stand (right) and arm over the couch
d.rounded_rectangle((690, 170, 870, 860), radius=48, fill=LIGHT)
d.rounded_rectangle((250, 170, 870, 330), radius=48, fill=LIGHT)
# treatment head with collimator
d.rounded_rectangle((280, 230, 544, 430), radius=36, fill=LIGHT)
d.polygon([(330, 430), (494, 430), (462, 478), (362, 478)], fill=MID)
# rotation hint: a ring on the stand
d.ellipse((735, 470, 825, 560), outline=MID, width=18)

# couch and patient
d.rounded_rectangle((100, 712, 660, 760), radius=24, fill=WHITE)
d.rectangle((370, 760, 430, 860), fill=MID)
d.rounded_rectangle((130, 640, 580, 712), radius=36, fill=PATIENT)
d.ellipse((556, 628, 636, 708), fill=PATIENT)                # head
d.ellipse((378, 642, 446, 710), fill=RED)                    # target where the beam aims

out = sys.argv[1] if len(sys.argv) > 1 else "pytps/resources"
icon = img.resize((256, 256), Image.LANCZOS)
icon.save(f"{out}/pytps.png")
img.resize((256, 256), Image.LANCZOS).save(f"{out}/pytps.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
