# פריימי סגנון - בלנדר

סצנת השולחן (כיוון A מועדון לילה + רגע שיא מ-C), נבנית כולה מקוד.

```bash
uv venv -p 3.13 bl && VIRTUAL_ENV=$PWD/bl uv pip install bpy==5.3.1 pillow numpy
bl/bin/python cards.py tex          # טקסטורות קלפים וכפתור דילר
bl/bin/python scene.py seat final   # seat | allin | pot | wide | all ; preview | final
bl/bin/python post.py out/seat_final.png out/seat_final.jpg   # וינייט וגרעין
```
