;;; ============================================================================
;;;  room-dims.lsp  —  أبعاد غرفة مستطيلة بسلسلة أبعاد كاملة
;;;  الاستخدام:  الأمر  RMDIM
;;;  يُطلب منك: نقطتان متقابلتان على الوجه الداخلي للحوائط + سماكة الحائط
;;;  الناتج:     خطوط أبعاد داخلية وخارجية على الجهات الأربع + نمط أبعاد DF-MM
;;; ----------------------------------------------------------------------------
;;;  حالة التحقق (اقرأها قبل الاستخدام):
;;;   • تم فحصه بقارئ Lisp آلي: توازن الأقواس، أسماء الدوال، عدد الحجج.
;;;   • لم يُشغَّل داخل أوتوكاد — لا يوجد أوتوكاد في بيئة الإنشاء.
;;;   • يعتمد على دوال أوتوليسب قياسية فقط: getpoint, getreal, command,
;;;     entmake, tblsearch, tblnew, getvar, setvar, princ.
;;;   • يحتاج أن يكون النص والأبعاد بوحدة الرسم نفسها (مم في لوحتنا).
;;; ============================================================================

(defun rd:ensure-dimstyle (name txth / )
  (if (not (tblsearch "DIMSTYLE" name))
    (progn
      (command "_.-DIMSTYLE" "_Save" name)
      (command "_.-DIMSTYLE" "_Restore" name)))
  (setvar "DIMTXT" txth)
  (setvar "DIMASZ" (* txth 0.5))
  (setvar "DIMEXE" (* txth 0.5))
  (setvar "DIMGAP" (* txth 0.32))
  (setvar "DIMDEC" 0)
  (setvar "DIMLFAC" 1.0)
  (setvar "DIMSCALE" 1.0)
  (princ))

(defun rd:layer (name color / )
  (if (not (tblsearch "LAYER" name))
    (entmake (list '(0 . "LAYER") '(100 . "AcDbSymbolTableRecord")
                   '(100 . "AcDbLayerTableRecord")
                   (cons 2 name) '(70 . 0) (cons 62 color)
                   '(6 . "Continuous"))))
  (princ))

(defun rd:dim-h (x1 x2 y ybase / p1 p2 pb)
  (setq p1 (list x1 y) p2 (list x2 y) pb (list x1 ybase))
  (command "_.DIMLINEAR" p1 p2 "_H" pb)
  (princ))

(defun rd:dim-v (y1 y2 x xbase / p1 p2 pb)
  (setq p1 (list x y1) p2 (list x y2) pb (list xbase y1))
  (command "_.DIMLINEAR" p1 p2 "_V" pb)
  (princ))

(defun c:RMDIM ( / p1 p2 t w x1 x2 y1 y2 off txt)
  (rd:layer "A-DIM" 11)
  (rd:layer "A-WALL" 7)
  (rd:ensure-dimstyle "DF-MM" 140.0)
  (setq p1 (getpoint "\nالنقطة الأولى على الوجه الداخلي للحائط: "))
  (if (not p1) (progn (princ "\nتم الإلغاء.") (exit)))
  (setq p2 (getpoint p1 "\nالنقطة المقابلة: "))
  (if (not p2) (progn (princ "\nتم الإلغاء.") (exit)))
  (setq t (getreal "\nسماكة الحائط بالمليمتر <250>: "))
  (if (not t) (setq t 250.0))
  (setq x1 (min (car p1) (car p2)) x2 (max (car p1) (car p2)))
  (setq y1 (min (cadr p1) (cadr p2)) y2 (max (cadr p1) (cadr p2)))
  (setq off (* 1.4 t))
  (setvar "CLAYER" "A-DIM")
  (rd:dim-h x1 x2 y1 (- y1 off))
  (rd:dim-h x1 x2 y2 (+ y2 off))
  (rd:dim-v y1 y2 x1 (- x1 off))
  (rd:dim-v y1 y2 x2 (+ x2 off))
  (rd:dim-h (- x1 t) (+ x2 t) y1 (- y1 (* 2.2 t)))
  (rd:dim-v (- y1 t) (+ y2 t) x1 (- x1 (* 2.2 t)))
  (setq txt (strcat "الصافي " (rtos (- x2 x1) 2 0) " × " (rtos (- y2 y1) 2 0) " مم"))
  (princ (strcat "\n" txt))
  (princ "\nتم رسم سلسلة الأبعاد. راجع المقاسات قبل الاعتماد.")
  (princ))

(princ "\nroom-dims محمّل. اكتب RMDIM لبدء رسم أبعاد الغرفة.")
(princ)
