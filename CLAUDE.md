# Hardware Inventory: guide for agents

The owner is new to hardware. This folder is their parts inventory, and it is meant
to be used by agents to plan hardware projects with parts they already own. Explain
things plainly, and always let them *see* the parts you refer to.

## Files
- `inventory.json`: the source of truth. `categories` (name + ID prefix) and `items`.
- `images/<ID>-<n>.jpg`: cropped photo(s) of each item (the first is the main photo).
- `HardwarePics/`: original phone photos (`photos[].source` points here). `HardwarePics/uploads/` holds originals of photos added through the web page.
- `OrderPics/`: photos of order screens (Robu.in and Amazon.in). These are blurry and only partly readable.
- `app/index.html` + `serve.py`: the web page for viewing and editing (`python3 serve.py`, then http://localhost:8765).
- `tools/crop.py`: crops a part out of a photo. `tools/check.py`: validates `inventory.json`.
- `projects/`: one Markdown file per project the owner builds (create it when needed).

## Item fields
`id`, `name`, `category`, `quantity`, `location` (where it's stored; often empty so far),
`part_number`, `summary` (one line: what it does), `description` (plain English, how it's used),
`specs` (object, only confirmed facts), `tags`, `photos` [{file, source}],
`confidence` (high/medium/low), `review` (open question for the owner; empty = none),
`order` ({vendor, order_id, date, unit_price} or null), `notes`.

IDs are `<PREFIX>-NNN` using the category's prefix (BRD, COM, DRV, IC, SEN, DSP, MOT, INP, PWR, PRT, TOOL, STO, KIT).
Never reuse or renumber an existing ID, because project notes refer to them.

## When helping with a project
1. Read `inventory.json` first and build from parts the owner already has.
2. Every time you name a part, give its ID, a link to its photo and a link to its page, for example:
   **SEN-001** HC-SR04 ultrasonic sensor: [photo](images/SEN-001-1.jpg) · http://localhost:8765/#SEN-001
3. Check `quantity`. List anything missing separately as **To buy**, with a short reason.
4. Treat items with a non-empty `review` or `confidence` other than high as uncertain: say so, and ask the owner to confirm before relying on them.
5. Watch voltage levels: Raspberry Pi 5 (BRD-001) and the C2000 LaunchPad (BRD-003) use 3.3V logic; the Arduino (BRD-002) and most hobby modules use 5V. Point out where a level shifter or voltage divider is needed. Never wire mains voltage in beginner projects.
6. Save the plan as `projects/<short-name>.md`: goal, parts table (ID, name, qty, photo link), wiring as a pin-to-pin table, code, and steps to test.
   Don't change quantities just because a project uses a part, unless the owner asks.

## When adding or editing items
- With the server running, editing `inventory.json` directly is fine: the page reads it fresh on every load. Don't edit while the owner has the same item open in the page.
- New photo: look at it, then crop each part separately:
  `python3 tools/crop.py HardwarePics/<file>.jpg images/<ID>-1.jpg --box X0 Y0 X1 Y1 --rotate DEG`
  (box = fractions of the raw image; EXIF orientation is ignored on purpose. View the result to check it.)
- If a photo shows several parts, create one item per part, each with its own crop.
- Write `summary`/`description` for a beginner. Put a value in `specs` only if it is printed on the part, shown on the order, or standard for a positively identified part number. Never guess.
- If anything is unclear (value, model, quantity), set `review` to a short, specific question and lower `confidence`.
- Keep JSON formatting: 2-space indent, UTF-8 (₹ and Ω stay as is). Run `python3 tools/check.py` afterwards.
- Deleting: through the page or `DELETE /api/items/<id>` (photos move to `images/deleted/`). Ask the owner before deleting.
