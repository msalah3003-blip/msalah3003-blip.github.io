;;; ============================================================
;;; BEAMSEC — أمر أوتوكاد (AutoLISP) يرسم مقطع كمرة خرسانية
;;; ------------------------------------------------------------------
;;; إيه اللي بيعمله: بيرسم حدود المقطع · الكانة · أسياخ التسليح (صف واحد
;;;   أو طبقتين) · محاور المقطع · بعدين (عرض × عمق) · نص بالمواصفة.
;;;   كل عنصر على لاير منفصل: BEAM-OUTLINE · BEAM-BARS · BEAM-STRUP
;;;   (BEAM-STIRRUP) · BEAM-CENTER · BEAM-DIMS · BEAM-TEXT.
;;; بيفحص بنفسه: الخلوص الصافي بين الأسياخ (الحد max(25mm, d_b))،
;;;   ولو الأسياخ مش داخلة في صف واحد يوزّع طبقتين، ولو مش داخلة في
;;;   طبقتين يرفض يرسم ويكتب السبب — مش بيرسم تصميم مستحيل.
;;; ------------------------------------------------------------------
;;; محتاج: أوتوكاد (أي إصدار فيه AutoLISP). الوحدات: ميليمتر.
;;; الحالة: مش مجرَّب جوه أوتوكاد. الهندسة (إحداثيات ومسافات) اتحققت
;;;   حسابيًا ببايثون على حالات: 300×600/4Ø16 · 300/6Ø16 طبقتين ·
;;;   250/9Ø16 (يرفض). تشغيل الأمر نفسه في أوتوكاد: مش متحقق.
;;; مرتبط بورقة التصميم: https://msalah3003-blip.github.io/green-encyclopedia/beam.html
;;; التاريخ: 2 يناير 2027
;;; ============================================================
;;; ============================================================
;;; BEAMSEC — يرسم مقطع كمرة خرسانية من نتائج ورقة التصميم
;;; موسوعة المباني الخضراء — أداة تصميم
;;; التشغيل: اكتب BEAMSEC في سطر أوامر أوتوكاد
;;; كل عنصر على لاير منفصل: الخطوط · الأسياخ · الكانة · المحاور · الأبعاد · النصوص
;;; الوحدات: الميليمتر (تأكد إن UNITS = mm قبل التشغيل)
;;; ============================================================

(defun c:BEAMSEC ( / *error* old-osm old-cmd b h c db nb ds sp pt x0 y0 x1 y1
                     i cx cy r as prow px py )
  (vl-load-com)

  ;; ---- حماية: استرجاع الإعدادات عند أي خطأ ----
  (defun *error* (msg)
    (if old-osm (setvar "OSMODE" old-osm))
    (if old-cmd (setvar "CMDECHO" old-cmd))
    (command "_.UNDO" "_END")
    (princ (strcat "\n[BEAMSEC] توقف: " (if msg msg "خطأ غير معروف")))
    (princ)
  )

  (setq old-osm (getvar "OSMODE") old-cmd (getvar "CMDECHO"))
  (setvar "CMDECHO" 0)

  ;; ---- المدخلات ----
  (setq b  (getreal "\nعرض المقطع b (mm) <250>: "))
  (if (not b) (setq b 250.0))
  (setq h  (getreal "\nعمق المقطع h (mm) <500>: "))
  (if (not h) (setq h 500.0))
  (setq c  (getreal "\nالغطاء الصافي c (mm) <40>: "))
  (if (not c) (setq c 40.0))
  (setq ds (getreal "\nقطر الكانة (mm) <10>: "))
  (if (not ds) (setq ds 10.0))
  (setq db (getreal "\nقطر سيخ التسليح (mm) <16>: "))
  (if (not db) (setq db 16.0))
  (setq nb (getint "\nعدد الأسياخ <9>: "))
  (if (not nb) (setq nb 9))

  ;; ---- نقطة الإدراج ----
  (setq pt (getpoint "\nنقطة إدراج المقطع: "))
  (if (not pt) (progn (princ "\nتم الإلغاء.") (exit)))
  (setq x0 (car pt) y0 (cadr pt) x1 (+ x0 b) y1 (+ y0 h))

  ;; ---- اللايرات ----
  (foreach l (list
      (list "BEAM-OUTLINE" 7 "Continuous")
      (list "BEAM-BARS"    1 "Continuous")
      (list "BEAM-STIRRUP" 3 "Continuous")
      (list "BEAM-CENTER"  8 "CENTER")
      (list "BEAM-DIMS"    4 "Continuous")
      (list "BEAM-TEXT"    2 "Continuous"))
    (if (not (tblsearch "LAYER" (car l)))
      (command "_.LAYER" "_M" (car l) "_C" (cadr l) "" "_L" (caddr l) "" "")
    )
  )

  (command "_.UNDO" "_BEGIN")

  ;; ---- 1) حدود المقطع ----
  (setvar "CLAYER" "BEAM-OUTLINE")
  (command "_.RECTANG" (list x0 y0) (list x1 y1))

  ;; ---- 2) الكانة (داخل الغطاء) ----
  (setq px (+ x0 c) py (+ y0 c))
  (setvar "CLAYER" "BEAM-STIRRUP")
  (command "_.RECTANG" (list px py) (list (- x1 c) (- y1 c)))

  ;; ---- 3) فحص الخلوص وتوزيع الأسياخ (صف واحد أو طبقتين) ----
  (setvar "CLAYER" "BEAM-BARS")
  (setq r  (/ db 2.0))
  (setq avail (- b (* 2.0 (+ c ds))))          ; العرض المتاح داخل الكانة
  (setq scl (max 25.0 db))                      ; الحد الأدنى للخلوص الصافي
  (setq mmax (fix (/ (+ avail scl) (+ db scl)))) ; أقصى عدد أسياخ في صف واحد
  (setq gap (max 25.0 db))                      ; الخلوص بين الطبقتين
  (setq n1 nb n2 0 lay 1)
  (if (> nb mmax)
    (progn
      (setq n1 (min (fix (/ nb 2.0)) mmax))
      (setq n1 (if (< (* 2 n1) nb) n1 (max 1 (1- n1))))
      (setq n2 (- nb n1))
      (if (> n2 mmax)
        (setq lay 99)
        (setq lay 2)
      )
    )
  )

  (if (= lay 99)
    (princ (strcat "\n[BEAMSEC] تحذير: " (itoa nb) "Ø" (rtos db 2 0)
                   " مش داخل في عرض " (rtos b 2 0)
                   " mm حتى في طبقتين (أقصى " (itoa (* 2 mmax))
                   " سيخ). الأسياخ لم تُرسم — كبّر العرض أو القطر."))
    (progn
      ;; الصف الأول (السفلي)
      (setq cy (+ y0 c ds r))
      (setq sp1 (if (> n1 1) (/ (- avail db) (1- n1)) 0.0))
      (setq i 0)
      (while (< i n1)
        (setq cx (+ x0 c ds r (* i sp1)))
        (command "_.CIRCLE" (list cx cy) r)
        (command "_.HATCH" "_SOLID" (list cx cy) "")
        (setq i (1+ i))
      )
      ;; الصف الثاني
      (if (= lay 2)
        (progn
          (setq cy2 (+ cy db gap))
          (setq sp2 (if (> n2 1) (/ (- avail db) (1- n2)) 0.0))
          (setq i 0)
          (while (< i n2)
            (setq cx (+ x0 c ds r (* i sp2)))
            (command "_.CIRCLE" (list cx cy2) r)
            (command "_.HATCH" "_SOLID" (list cx cy2) "")
            (setq i (1+ i))
          )
        )
      )
      (princ (strcat "\n[BEAMSEC] الخلوص الصافي " (rtos (if (= lay 2) gap sp1) 2 1)
                     " mm · الطبقات: " (itoa lay)
                     (if (= lay 2) (strcat " (" (itoa n1) "+" (itoa n2) ")") "")))
    )
  )

  ;; ---- 4) محاور المقطع ----
  (setvar "CLAYER" "BEAM-CENTER")
  (command "_.LINE" (list (- x0 (* 0.15 b)) (+ y0 (/ h 2.0)))
                   (list (+ x1 (* 0.15 b)) (+ y0 (/ h 2.0))) "")
  (command "_.LINE" (list (+ x0 (/ b 2.0)) (- y0 (* 0.15 h)))
                   (list (+ x0 (/ b 2.0)) (+ y1 (* 0.15 h))) "")

  ;; ---- 5) الأبعاد ----
  (setvar "CLAYER" "BEAM-DIMS")
  (command "_.DIMLINEAR" (list x0 y0) (list x1 y0) (list (+ x0 (/ b 2.0)) (- y0 (* 0.25 h))))
  (command "_.DIMLINEAR" (list x1 y0) (list x1 y1) (list (+ x1 (* 0.25 b)) (+ y0 (/ h 2.0))))

  ;; ---- 6) النصوص ----
  (setvar "CLAYER" "BEAM-TEXT")
  (command "_.TEXT" "_J" "_BL" (list x0 (+ y1 (* 0.08 h))) (* 0.06 h) 0
           (strcat (rtos b 2 0) "×" (rtos h 2 0) " mm"))
  (command "_.TEXT" "_J" "_BL" (list x0 (+ y1 (* 0.02 h))) (* 0.05 h) 0
           (strcat (itoa nb) "Ø" (rtos db 2 0) "  ·  كانة Ø" (rtos ds 2 0)
                   "  ·  غطاء " (rtos c 2 0) " mm"))

  (command "_.UNDO" "_END")
  (setvar "OSMODE" old-osm)
  (setvar "CMDECHO" old-cmd)

  (princ (strcat "\n[BEAMSEC] تم رسم المقطع "
                 (rtos b 2 0) "×" (rtos h 2 0) " · "
                 (itoa nb) "Ø" (rtos db 2 0)
                 " · الطبقات " (itoa lay)))
  (princ)
)

(princ "\nBEAMSEC محمّل — اكتب BEAMSEC لرسم مقطع كمرة.")
(princ)
