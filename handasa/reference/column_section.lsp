;;; ============================================================
;;; COLSEC — أمر أوتوكاد (AutoLISP) يرسم مقطع عمود خرساني
;;; ------------------------------------------------------------------
;;; إيه اللي بيعمله: بيرسم حدود المقطع · الكانة · الأسياخ الطولية (الأركان
;;;   + توزيع على الوش العلوي لو أكتر من 4) · محاور · بعدين · نص المواصفة
;;;   · وعلامة اتجاه البُعد اللي اتحسبت عليه النحافة λ.
;;; لايرات منفصلة: COL-OUTLINE · COL-BARS · COL-STIRRUP · COL-CENTER
;;;   · COL-DIMS · COL-TEXT · COL-AXISMARK
;;; ------------------------------------------------------------------
;;; محتاج: أوتوكاد (AutoLISP). الوحدات: ميليمتر.
;;; الحالة: مش مجرَّب جوه أوتوكاد. الهندسة اتحققت حسابيًا فقط.
;;; مرتبط بورقة التصميم: https://msalah3003-blip.github.io/green-encyclopedia/column.html
;;; التاريخ: 2 يناير 2027
;;; ============================================================

(defun c:COLSEC ( / *error* old-osm old-cmd b h c db nb ds ax pt x0 y0 x1 y1 r ins i pts px py)
  (defun *error* (msg)
    (if old-osm (setvar "OSMODE" old-osm))
    (if old-cmd (setvar "CMDECHO" old-cmd))
    (command "_.UNDO" "_END")
    (princ (strcat "\n[COLSEC] توقف: " (if msg msg "خطأ غير معروف")))
    (princ)
  )
  (setq old-osm (getvar "OSMODE") old-cmd (getvar "CMDECHO"))
  (setvar "CMDECHO" 0)

  (setq b  (getreal "\nعرض المقطع b (mm) <300>: "))  (if (not b) (setq b 300.0))
  (setq h  (getreal "\nعمق المقطع h (mm) <300>: "))  (if (not h) (setq h 300.0))
  (setq c  (getreal "\nالغطاء الصافي c (mm) <40>: ")) (if (not c) (setq c 40.0))
  (setq ds (getreal "\nقطر الكانة (mm) <8>: "))      (if (not ds) (setq ds 8.0))
  (setq db (getreal "\nقطر السيخ (mm) <16>: "))      (if (not db) (setq db 16.0))
  (setq nb (getint "\nعدد الأسياخ <4>: "))           (if (not nb) (setq nb 4))
  (setq ax (getstring "\nالبُعد المحسوب عليه النحافة [h/b] <h>: "))
  (if (= ax "") (setq ax "h"))

  (setq pt (getpoint "\nنقطة إدراج المقطع: "))
  (if (not pt) (progn (princ "\nتم الإلغاء.") (exit)))
  (setq x0 (car pt) y0 (cadr pt) x1 (+ x0 b) y1 (+ y0 h))

  (foreach l (list (list "COL-OUTLINE" 7 "Continuous") (list "COL-BARS" 1 "Continuous")
                   (list "COL-STIRRUP" 3 "Continuous") (list "COL-CENTER" 8 "CENTER")
                   (list "COL-DIMS" 4 "Continuous")   (list "COL-TEXT" 2 "Continuous")
                   (list "COL-AXISMARK" 30 "Continuous"))
    (if (not (tblsearch "LAYER" (car l)))
      (command "_.LAYER" "_M" (car l) "_C" (cadr l) "" "_L" (caddr l) "" "")
    )
  )

  (command "_.UNDO" "_BEGIN")

  (setvar "CLAYER" "COL-OUTLINE")
  (command "_.RECTANG" (list x0 y0) (list x1 y1))

  (setvar "CLAYER" "COL-STIRRUP")
  (command "_.RECTANG" (list (+ x0 c) (+ y0 c)) (list (- x1 c) (- y1 c)))

  ;; الأسياخ: 4 أركان + الباقي موزّع على الوش العلوي والسفلي
  (setvar "CLAYER" "COL-BARS")
  (setq r (/ db 2.0) ins (+ c ds r))
  (setq pts (list (list ins ins) (list (- b ins) ins) (list (- b ins) (- h ins)) (list ins (- h ins))))
  (setq extra (max 0 (- nb 4)) i 0)
  (while (< i extra)
    (setq px (+ ins (* (- b (* 2.0 ins)) (/ (float (1+ i)) (float (1+ extra))))))
    (setq pts (append pts (list (list px ins))))
    (setq i (1+ i))
  )
  (foreach p pts
    (setq cx (+ x0 (car p)) cy (+ y0 (cadr p)))
    (command "_.CIRCLE" (list cx cy) r)
    (command "_.HATCH" "_SOLID" (list cx cy) "")
  )

  (setvar "CLAYER" "COL-CENTER")
  (command "_.LINE" (list (- x0 (* 0.15 b)) (+ y0 (/ h 2.0))) (list (+ x1 (* 0.15 b)) (+ y0 (/ h 2.0))) "")
  (command "_.LINE" (list (+ x0 (/ b 2.0)) (- y0 (* 0.15 h))) (list (+ x0 (/ b 2.0)) (+ y1 (* 0.15 h))) "")

  (setvar "CLAYER" "COL-DIMS")
  (command "_.DIMLINEAR" (list x0 y0) (list x1 y0) (list (+ x0 (/ b 2.0)) (- y0 (* 0.25 h))))
  (command "_.DIMLINEAR" (list x1 y0) (list x1 y1) (list (+ x1 (* 0.25 b)) (+ y0 (/ h 2.0))))

  ;; علامة اتجاه البُعد المحسوب عليه النحافة
  (setvar "CLAYER" "COL-AXISMARK")
  (command "_.LINE" (list x0 (+ y1 (* 0.12 h))) (list x1 (+ y1 (* 0.12 h))) "")
  (setvar "CLAYER" "COL-TEXT")
  (command "_.TEXT" "_J" "_BL" (list x0 (+ y1 (* 0.16 h))) (* 0.06 h) 0
           (strcat "λ على البُعد " ax " = " (rtos (if (= ax "h") h b) 2 0)))
  (command "_.TEXT" "_J" "_BL" (list x0 (+ y1 (* 0.02 h))) (* 0.05 h) 0
           (strcat (rtos b 2 0) "×" (rtos h 2 0) " mm · " (itoa nb) "Ø" (rtos db 2 0)
                   " · كانة Ø" (rtos ds 2 0) " · غطاء " (rtos c 2 0)))

  (command "_.UNDO" "_END")
  (setvar "OSMODE" old-osm)
  (setvar "CMDECHO" old-cmd)
  (princ (strcat "\n[COLSEC] تم رسم مقطع " (rtos b 2 0) "×" (rtos h 2 0)
                 " · " (itoa nb) "Ø" (rtos db 2 0) " · النحافة محسوبة على " ax))
  (princ)
)
(princ "\nCOLSEC محمّل — اكتب COLSEC لرسم مقطع عمود.")
(princ)
