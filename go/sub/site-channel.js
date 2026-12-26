/* مفتاح إعداد واحد لقناة الموقع (main، ٢٦/١٢).
   القناة اللي زر الاشتراك بيوجّه ليها في كل صفحات الموقع. سيبه null لحد ما تتحدد:
   حطّ channel_id (والـhandle للتوضيح) وسطر واحد هنا يثبّت كل الأزرار على القناة دي
   بدل الدوران العشوائي. ow-rand.js بيقرا الملف ده قبل أي حاجة؛ لو null بيرجع للسلوك القديم. */
window.SITE_CHANNEL = {
  channel_id: null,
  channel_handle: null,
  set_at: null,
  set_by: null
};
