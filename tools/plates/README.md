# Plates

Per-article explanatory plates, drawn with PIL (raqm is available, so Arabic shapes and joins correctly).

Rules from main (08 Dec 06:32):
- One plate per article, drawn for the paragraph it explains, not a generic illustration.
- Palette: cream #F7F3E8 or deep maroon #4A1E1A field, gold #C9A227 accent, dark teal #0F3D3E footer band reading «عالم واحد ONE WORLD».
- Animated webp, clean file name from the first upload.

Pipeline:
1. Write a small script like the two here (1200x675, 3-5 frames, method=4, quality=88).
2. Render a still preview and LOOK at it with tools read before publishing: Arabic joins, no Latin text in the Arabic font (use DejaVuSans-Bold for digits and Latin), nothing clipped at the edges, footer not overlapping.
3. Commit the webp to the oneworld-explained repo root, wait for https://msalah3003-blip.github.io/oneworld-explained/<name>.webp to return 200.
4. Insert into the published post: open its edit URL, set CodeMirror value with the image block after the first paragraph, click the تعديل button BY REF, then verify the served page shows the image, the caption, and an unchanged h2 count.
