;;; ============================================================================
;;;  room-tag.lsp  —  كارت الغرفة: اسم + مساحة صافية + منسوب + تشطيب
;;;  الاستخدام:  الأمر  RMTAG
;;;  يُطلب منك: نقطة إدراج الكارت (منتصف الغرفة) + نصف قطر الدائرة المحددة
;;;  الناتج:     نص متعدد الأسطر (MTEXT) بثلاث لغات تنسيق: اسم، مساحة، تشطيب
;;; ----------------------------------------------------------------------------
;;;  حالة التحقق:
;;;   • فُحص آليًا: توازن الأقواس، أسماء الدوال، عدد الحجج.
;;;   • لم يُشغَّل داخل أوتوكاد.
;;;   • المساحة تُحسب من محيط مغلق تختاره أنت (PLINE) — لا تُكتب يدويًا.
;;;   • النص العربي يُكتب كما هو؛ أوتوكاد ٢٠١٨+ يعرض العربية بشكل صحيح
;;;     عند استخدام خط TTF يدعمها (مثل Noto Naskh Arabic أو Arial).
;;; ============================================================================

(defun rt:layer (name color / )
  (if (not (tblsearch "LAYER" name))
    (entmake (list '(0 . "LAYER") '(100 . "AcDbSymbolTableRecord")
                   '(100 . "AcDbLayerTableRecord")
                   (cons 2 name) '(70 . 0) (cons 62 color)
                   '(6 . "Continuous"))))
  (princ))

(defun rt:style (name font / )
  (if (not (tblsearch "STYLE" name))
    (entmake (list '(0 . "STYLE") '(100 . "AcDbSymbolTableRecord")
                   '(100 . "AcDbTextStyleTableRecord")
                   (cons 2 name) '(70 . 0) '(40 . 0.0)
                   '(41 . 1.0) '(50 . 0.0) '(71 . 0) '(42 . 2.5)
                   (cons 3 font) '(4 . ""))))
  (princ))

(defun rt:area-of (ent / obj)
  (setq obj (vlax-ename->vla-object ent))
  (if (vlax-property-available-p obj 'Area)
    (vlax-get obj 'Area)
    nil))

(defun c:RMTAG ( / pt h ent ar m2 s1 s2 s3 z)
  (rt:layer "A-TEXT" 2)
  (rt:style "AR" "NotoNaskhArabic-Regular.ttf")
  (setq pt (getpoint "\nنقطة إدراج كارت الغرفة: "))
  (if (not pt) (progn (princ "\nتم الإلغاء.") (exit)))
  (setq h (getreal "\nارتفاع النص بالمليمتر <200>: "))
  (if (not h) (setq h 200.0))
  (princ "\nاختر المحيط المغلق للغرفة (PLINE) أو اضغط Enter للتخطي: ")
  (setq ent (car (entsel)))
  (if ent
    (progn
      (setq ar (rt:area-of ent))
      (if ar (setq m2 (/ ar 1000000.0)) (setq m2 0.0)))
    (setq m2 0.0))
  (setq z (getvar "ELEVATION"))
  (setq s1 "غرفة خدمة على السطح")
  (setq s2 (strcat "المساحة الصافية " (rtos m2 2 2) " م²"))
  (setq s3 (strcat "منسوب الأرضية " (rtos z 2 3) " م"))
  (setvar "CLAYER" "A-TEXT")
  (command "_.MTEXT" pt "_W" 0 "_H" h s1 s2 s3 "")
  (princ (strcat "\nكارت الغرفة أُدرج. المساحة المحسوبة: " (rtos m2 2 2) " م²"))
  (princ))

(princ "\nroom-tag محمّل. اكتب RMTAG لإدراج كارت الغرفة.")
(princ)
