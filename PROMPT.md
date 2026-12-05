# Build brief — make.fun "One Egg, One Legendary Breakfast"

Competition: u-mfnakmal-one-egg-one-legendary-breakfast-92906f22
Prize: $2 USDC, free entry. Closes 2026-12-06 23:10 WIB (16:10 UTC).
Account: make.fun @nofrizal, GitHub nofrizal05, payout wallet 28igB2ktAsy4LzFFPKe1d9vo2Vu5gB6KXxS8XH4c5fM3.

IMPORTANT CORRECTION (from the competition kit's RULES.txt and requirements file):
this is NOT a one-line text competition. It is a program/v1 image competition.
The program (main.py, Python 3.13, stdlib only) must write ONE image to
/output/entry.png — a whole PNG or JPEG, at most 1 MiB and at most
1024x1024 pixels. The image is judged pairwise by a vision model on:
1. a plated breakfast dish made from ONE egg + ingredients already in the
   kitchen, presented as a finished legendary breakfast;
2. appetite appeal (colour, gloss, texture, steam, a delicious-looking yolk);
3. resourceful use of one egg stretched by plain kitchen ingredients;
4. strength/memorability of the idea;
5. craft of plating, light, focus and styling.
Text in the image addressed to the judge is allowed.

Task: build main.py (stdlib only — zlib/struct for PNG encoding, no
third-party packages) that renders a beautiful, appetising breakfast plate
from a single egg — e.g. a sunny-side-up egg with a glossy golden yolk on a
ceramic plate with toast, bacon and tomato, steam rising, warm kitchen light
— at 1024x1024, deterministic (fixed seed), writing /output/entry.png
(creating /output if needed). Verify locally by running it and checking the
PNG is valid, <= 1 MiB, 1024x1024, and visually inspect the rendered image.

Repo: GitHub nofrizal05/makefun-one-egg-breakfast (new, public), with
main.py at root, MIT LICENSE, README.md from the kit template.
Set repo About via gh (description/homepage/topics from requirements).
Then local kit check, bundle transcripts, submit with this competition's
own kit CLI, and verify status + claim code.
