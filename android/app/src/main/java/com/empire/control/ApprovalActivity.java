package com.empire.control;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.graphics.Color;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.text.InputFilter;
import android.text.InputType;
import android.util.Base64;
import android.view.View;
import android.view.WindowManager;
import android.widget.*;
import java.net.URL;
import javax.net.ssl.HttpsURLConnection;
import java.nio.charset.StandardCharsets;
import java.io.InputStream;
import java.io.ByteArrayOutputStream;
import java.security.*;
import java.security.spec.ECGenParameterSpec;
import java.util.Locale;
import java.util.ArrayList;
import java.util.Collections;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.*;

/** Private native screen. Signing and card data never cross a WebView bridge. */
public final class ApprovalActivity extends Activity {
  private static final String HOST="https://oneworld-approvals.m-salah3003.workers.dev";
  private static final String ALIAS="oneworld.approvals.phone.v2";
  private final ExecutorService worker=Executors.newSingleThreadExecutor();
  private LinearLayout root;
  private boolean stopped;
  private String ref;
  private KeyStore store;
  private interface Job { void run() throws Exception; }
  private class Reply { final int status; final JSONObject json; Reply(int s,JSONObject j){status=s;json=j;} }
  @Override protected void onCreate(Bundle saved){
    super.onCreate(saved); getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
    renderFrame();txt("جاري التحقق…",16); async(()->{openKey(); load();});
  }
  @Override protected void onDestroy(){stopped=true;worker.shutdownNow();super.onDestroy();}
  private void ui(Runnable r){runOnUiThread(()->{if(!stopped&&!isFinishing()) r.run();});}
  private void async(Job j){worker.submit(()->{try { j.run(); } catch (Exception e){ui(()->fail("تعذّر الاتصال بصندوق القرارات. لم يُؤكَّد أي تغيير.")); }});}
  private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
  private void renderFrame(){
    ScrollView s=new ScrollView(this);s.setFillViewport(true);s.setBackgroundColor(Color.rgb(18,24,40));
    root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setPadding(dp(18),dp(16),dp(18),dp(24));root.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);s.addView(root);setContentView(s);
    txt("صندوق القرارات",26);btn("رجوع للتطبيق",()->finish());
  }
  private TextView txt(String t,int size){TextView v=new TextView(this);v.setText(t);v.setTextColor(Color.WHITE);v.setTextSize(size);v.setPadding(0,dp(7),0,dp(7));root.addView(v);return v;}
  private void btn(String t,Runnable r){Button b=new Button(this);b.setText(t);b.setAllCaps(false);root.addView(b);b.setOnClickListener(v->r.run());}
  private void fail(String text){renderFrame();txt(text,16);btn("حاول تاني",()->{renderFrame();txt("جاري التحقق…",16);async(()->{openKey();load();});});}
  private void openKey() throws Exception {
    store=KeyStore.getInstance("AndroidKeyStore");store.load(null);
    if(!store.containsAlias(ALIAS)){
      KeyPairGenerator g=KeyPairGenerator.getInstance("EC","AndroidKeyStore");
      g.initialize(new KeyGenParameterSpec.Builder(ALIAS,KeyProperties.PURPOSE_SIGN).setAlgorithmParameterSpec(new ECGenParameterSpec("secp256r1")).setDigests(KeyProperties.DIGEST_SHA256).build());g.generateKeyPair();
    }
    ref=hex(hash(store.getCertificate(ALIAS).getPublicKey().getEncoded())).substring(0,24);
  }
  private byte[] hash(byte[] data) throws Exception{return MessageDigest.getInstance("SHA-256").digest(data);}
  private static String hex(byte[] b){StringBuilder s=new StringBuilder(b.length*2);for(byte x:b){int v=x&255;s.append("0123456789abcdef".charAt(v>>4)).append("0123456789abcdef".charAt(v&15));}return s.toString();}
  private static String b64(byte[] b){return Base64.encodeToString(b,Base64.URL_SAFE|Base64.NO_PADDING|Base64.NO_WRAP);}
  private static String nonce(){byte[] b=new byte[16];new SecureRandom().nextBytes(b);return hex(b);}
  private static byte[] utf8(String s){return s.getBytes(StandardCharsets.UTF_8);}
  private String sign(String data) throws Exception{Signature s=Signature.getInstance("SHA256withECDSA");s.initSign((PrivateKey)store.getKey(ALIAS,null));s.update(utf8(data));return b64(s.sign());}
  private Reply call(String method,String path,JSONObject b,boolean sign) throws Exception {
    String raw=b==null?"":b.toString();
    HttpsURLConnection c=(HttpsURLConnection)new URL(HOST+path).openConnection();
    try {
      c.setInstanceFollowRedirects(false);c.setUseCaches(false);c.setConnectTimeout(8000);c.setReadTimeout(12000);c.setRequestMethod(method);
      c.setRequestProperty("Accept","application/json");
      if(sign){long ts=System.currentTimeMillis();String n=nonce();c.setRequestProperty("X-OW-Ref",ref);c.setRequestProperty("X-OW-Time",Long.toString(ts));c.setRequestProperty("X-OW-Nonce",n);c.setRequestProperty("X-OW-Proof",sign(String.join("\n","OW-APP-V2",method,path,ref,Long.toString(ts),n,hex(hash(utf8(raw))))));}
      if(b!=null){byte[] data=utf8(raw);c.setDoOutput(true);c.setRequestProperty("Content-Type","application/json; charset=utf-8");c.setFixedLengthStreamingMode(data.length);try(java.io.OutputStream o=c.getOutputStream()){o.write(data);}}
      int status=c.getResponseCode();
      if(status<200||status>=300)return new Reply(status,new JSONObject());
      try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
        byte[] buf=new byte[4096];int read;while((read=in.read(buf))!=-1){if(out.size()+read>4000000)throw new IllegalStateException();out.write(buf,0,read);}return new Reply(status,new JSONObject(out.toString("UTF-8")));
      }
    } finally {c.disconnect();}
  }
  private void load() throws Exception {
    Reply r=call("GET","/v2/list",null,true);
    if(r.status==403){ui(()->pairScreen(""));return;}
    if(r.status!=200){ui(()->fail("الصندوق مش متاح دلوقتي. مفيش طلبات اتعرضت."));return;}
    JSONArray items=r.json.getJSONArray("items");ui(()->showCards(items));
  }
  private final String REQUEST_PREFS="approval_reverse_pending";
  private String pending(){return getSharedPreferences(REQUEST_PREFS,MODE_PRIVATE).getString("request","");}
  private void remember(String id,long at){getSharedPreferences(REQUEST_PREFS,MODE_PRIVATE).edit().putString("request",id).putLong("expires",at).apply();}
  private void pairScreen(String notice){
    renderFrame();txt("اربط التليفون مرة واحدة",20);
    String id=pending();long expires=getSharedPreferences(REQUEST_PREFS,MODE_PRIVATE).getLong("expires",0L);
    if(!notice.isEmpty())txt(notice,15);
    if(id.matches("[a-f0-9]{24}")&&expires>System.currentTimeMillis()){
      txt("ابعت المرجع ده في نفس محادثة تيليجرام الخاصة، وبعد ما يتوافق عليه اضغط تحقق من الربط.",16);
      TextView rv=txt(id.toUpperCase(Locale.ROOT),19);rv.setTextDirection(View.TEXT_DIRECTION_LTR);rv.setTextIsSelectable(true);
      btn("تحقق من الربط",()->{renderFrame();txt("جاري التحقق…",16);async(()->finishPair(id));});
    }else{
      txt("جاري تجهيز مرجع ربط غير سري…",16); async(this::openRequest);
    }
  }
  private void pairBlocked(){
    renderFrame();txt("فيه تليفون متسجل بالفعل على الصندوق",20);
    txt("الربط الجديد مش ممكن غير لما الربط القديم يتنقل. اطلب من صاحب الصندوق ينقل الربط للتليفون ده.",16);
  }
  private void openRequest() throws Exception {
    Reply c=call("POST","/v3/pair/challenge",new JSONObject().put("purpose","register").put("ref",ref),false);
    if(c.status!=201){ui(()->fail("تجهيز مرجع الربط مش متاح دلوقتي. الصندوق لسه مقفول."));return;}
    String n=c.json.getString("nonce");
    if(!n.matches("[a-f0-9]{32}"))throw new IllegalStateException();
    JSONObject b=new JSONObject().put("ref",ref).put("pk",b64(store.getCertificate(ALIAS).getPublicKey().getEncoded())).put("nonce",n).put("sig",sign(String.join("\n","OW-REVERSE-REGISTER",ref,n)));
    Reply r=call("POST","/v3/pair/register",b,false);
    if(r.status==409){ui(this::pairBlocked);return;}
    if(r.status!=201&&r.status!=200){ui(()->fail("الربط مش متاح دلوقتي. الصندوق لسه مقفول."));return;}
    String id=r.json.getString("id");long expires=r.json.getLong("expires_ms");if(!id.matches("[a-f0-9]{24}")||expires<=System.currentTimeMillis()){ui(()->fail("المرجع اتأخر أو وقت التليفون مش مضبوط."));return;}
    remember(id,expires);ui(()->pairScreen(""));
  }
  private void finishPair(String id) throws Exception {
    if(call("GET","/v2/status",null,true).status==200){remember("",0);load();return;}
    Reply c=call("POST","/v3/pair/challenge",new JSONObject().put("purpose","finish").put("ref",ref).put("id",id),false);
    if(c.status==409){ui(()->pairScreen("الربط لسه مستني الموافقة أو المرجع انتهى."));return;}
    if(c.status!=201){ui(()->pairScreen("التحقق من الربط مش متاح دلوقتي."));return;}
    String n=c.json.getString("nonce");if(!n.matches("[a-f0-9]{32}"))throw new IllegalStateException();
    JSONObject b=new JSONObject().put("ref",ref).put("id",id).put("nonce",n).put("sig",sign(String.join("\n","OW-REVERSE-FINISH",ref,id,n)));
    Reply r=call("POST","/v3/pair/finish",b,false);
    if(r.status==201||call("GET","/v2/status",null,true).status==200){remember("",0);load();return;}
    ui(()->pairScreen("الربط ما اتأكدش. الصندوق لسه مقفول."));
  }
  private void showCards(JSONArray items){
    renderFrame();btn("تحديث الطلبات",()->{renderFrame();txt("جاري التحقق…",16);async(this::load);});
    ArrayList<JSONObject> rows=new ArrayList<>();for(int i=0;i<items.length();i++){JSONObject j=items.optJSONObject(i);if(j!=null)rows.add(j);}
    Collections.sort(rows,(a,b)->{boolean ap=a.optString("state").equals("pending"),bp=b.optString("state").equals("pending");return ap==bp?(ap?a.optString("expires_at").compareTo(b.optString("expires_at")):b.optString("created_at").compareTo(a.optString("created_at"))):(ap?-1:1);});
    if(rows.isEmpty())txt("مفيش طلبات",18);
    for(JSONObject j:rows){
      String state=j.optString("state");txt(j.optString("title"),20);txt("إلى: "+j.optString("target"),14);
      txt("تاريخ الانتهاء (UTC): "+j.optString("expires_at"),13);
      if(!j.optString("tap").isEmpty())txt(j.optString("tap"),15);txt(j.optString("body"),16);
      String decision=j.optString("decision","");
      /* 13 Dec: an optional free-text field. Some decisions are not yes/no - a city, a district, a
         name, an amount. It is genuinely optional: a tap with nothing typed is still a valid decision,
         and the text travels with the choice. Cards without input_label look exactly as before. */
      final EditText in;
      String inputLabel=j.optString("input_label","");
      if(state.equals("pending")&&!inputLabel.isEmpty()){
        in=new EditText(this);
        in.setHint(inputLabel);
        in.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        in.setFilters(new InputFilter[]{new InputFilter.LengthFilter(500)});
        root.addView(in,new LinearLayout.LayoutParams(-1,-2));
      }else in=null;
      if(state.equals("pending")){JSONArray opts=j.optJSONArray("options");if(opts!=null)for(int k=0;k<opts.length();k++){final String o=opts.optString(k);if(!o.isEmpty())btn(label(o),()->ask(j,o,in));}}
      else {txt((state.equals("decided")?"القرار مسجل":state.equals("acted")?"تم التنفيذ":state.equals("superseded")?"اتبدل بطلب تاني":state.equals("expired")?"انتهت مدة الطلب":"الطلب غير متاح")+(decision.isEmpty()?"":": "+label(decision)),14);
        String dt=j.optString("decision_text","");
        if(!dt.isEmpty())txt("اللي اتكتب: "+dt,15);
        if(state.equals("decided"))btn("رجّع القرار قبل التنفيذ",()->ask(j,"revoke",null));}
      View line=new View(this);line.setBackgroundColor(Color.DKGRAY);root.addView(line,new LinearLayout.LayoutParams(-1,dp(1)));
    }
  }
  private String label(String o){return o.equals("approve")?"موافق":o.equals("decline")?"مش موافق":o.equals("revoke")?"رجّع القرار":o;}
  private void ask(JSONObject j,String o,EditText in){
    final String typed=in==null?"":in.getText().toString().trim();
    new AlertDialog.Builder(this).setTitle(j.optString("title"))
      .setMessage("تأكيد: "+label(o)+(typed.isEmpty()?"":"\n\nاللي كتبته: "+typed))
      .setNegativeButton("إلغاء",null)
      .setPositiveButton("تأكيد",(dlg,w)->{renderFrame();txt("جاري تسجيل الطلب…",16);async(()->{
        JSONObject b=new JSONObject().put("id",j.getString("id")).put("body_sha",j.getString("body_sha")).put("decision",o);
        if(!typed.isEmpty())b.put("text",typed);
        Reply r=call("POST","/v2/decide",b,true);
        if(r.status!=200){ui(()->fail("التغيير ما اتأكدش. حدّث القائمة قبل أي محاولة تانية."));return;}
        load();});}).show();
  }
}
