# Publishing to Blogger by hand (fallback)

`blogpublish.sh` is the normal path. These are the manual steps, for when the
editor changes and the script fails. Do them in the same order; the checks at
the end are the point, not the clicks.

Blog: `https://ala-ras-kol-daqiqa.blogspot.com/` — blog id `3042302932761023030`.

1. Open `https://www.blogger.com/blog/posts/3042302932761023030`.
   - Before writing anything: look for the exact title in the list. If it is
     already there, stop. Blogger has no delete, only «عودة إلى المسودّة».
2. Click «إنشاء مشاركة جديدة».
3. Title: click the field (`input[aria-label="العنوان"]`) and **type it with real
   keystrokes**. A scripted value set leaves the field looking right but the
   document clean, and the title is lost on save.
4. Body: the editor opens in HTML mode with a CodeMirror instance.
   - Set it with `document.querySelector('.CodeMirror').CodeMirror.setValue(html)`
     (this is what the script does).
   - If CodeMirror is gone, the editor may have switched back to the rich-text
     view: look for a `contenteditable` element, focus it, and insert with
     `document.execCommand('insertText', false, text)`.
   - Either way, read the body length back before publishing. Under ~500
     characters means the insert did not land.
5. Click «نشر».
6. A dialog appears: «هل تريد نشر المشاركة؟». Click **«تأكيد»**.
   - No dialog? Do not click «نشر» again. Open the posts list and check the post
     first — a second click can publish a duplicate.
7. Check, in the posts list (not on the blog page):
   - «المشاركات المنشورة» went up by one;
   - the post row says «تم نشرها», not «مسودة»;
   - the date on the row is today's Cairo date (the blog timezone is
     GMT+02:00 Cairo; if it reads a day behind, the timezone setting moved).
8. Then open the live post once and confirm the body length and the quote.

## Known failure modes

- **Silent draft.** «نشر» without «تأكيد» leaves the post as «مسودة» and the
  editor still looks published. Only the posts list tells the truth.
- **Dropped body.** Setting the value without marking the document dirty drops
  the body on save. Always read the length back.
- **Duplicate.** A retry after an unclear publish is how a duplicate happens.
  Check the list before publishing again.
- **Wrong date.** Blog timezone lives in Settings → «التنسيق» → «المنطقة الزمنية».
  It must be «(GMT+02:00) القاهرة».

## Notes from the first automated runs (23 Dec 2026)

- The accessibility tree prints the title field as
  `textbox "العنوان" value="..." [ref=nNNN]` — the value sits between the label and
  the ref. A regex that expects `label [ref=` will never match it.
- Blogger re-renders the editor shortly after it mounts and can wipe a value that
  was set too early. The script sets, reads back, and retries up to three times.
- A failed run can leave a draft with the right title and an empty body. The
  script recognises that draft by title and fills it instead of creating a second
  post. Drafts count as "exists": never create blindly after a failure.
