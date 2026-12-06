"""Additional launch pages; no remote trackers or fake contact details."""
from html import escape
from pathlib import Path
import re
LABELS={'en':('Terms','Contact','Clear saved preferences','Preferences cleared.'),'tr':('Kullanım koşulları','İletişim','Kaydedilmiş tercihleri temizle','Tercihler temizlendi.'),'de':('Nutzungsbedingungen','Kontakt','Gespeicherte Einstellungen löschen','Einstellungen gelöscht.'),'fr':('Conditions d’utilisation','Contact','Effacer les préférences enregistrées','Préférences effacées.'),'es':('Condiciones de uso','Contacto','Borrar preferencias guardadas','Preferencias borradas.'),'pt':('Termos de uso','Contato','Limpar preferências salvas','Preferências apagadas.'),'it':('Condizioni d’uso','Contatti','Cancella preferenze salvate','Preferenze cancellate.'),'ar':('شروط الاستخدام','اتصل بنا','مسح التفضيلات المحفوظة','تم مسح التفضيلات.'),'ru':('Условия использования','Контакты','Удалить сохранённые настройки','Настройки удалены.'),'hi':('उपयोग की शर्तें','संपर्क','सहेजी गई प्राथमिकताएँ मिटाएँ','प्राथमिकताएँ मिटाई गईं।')}
TERMS={
'en':'Use files you own or are authorized to process. Keep your original files and verify outputs before relying on them. Calculations and conversions are provided for general information; accuracy and availability are not guaranteed. Do not use the service to harm others or violate their rights. Applicable mandatory consumer rights are unaffected.',
'tr':'Yalnızca sahibi olduğunuz veya işleme yetkiniz bulunan dosyaları kullanın. Orijinalleri saklayın ve sonuçlara güvenmeden önce doğrulayın. Hesaplamalar ve dönüşümler genel bilgi amaçlıdır; doğruluk ve erişilebilirlik garanti edilmez. Hizmeti başkalarına zarar vermek veya haklarını ihlal etmek için kullanmayın. Emredici tüketici hakları saklıdır.',
'de':'Verarbeiten Sie nur eigene oder autorisierte Dateien. Bewahren Sie Originale auf und prüfen Sie die Ergebnisse. Berechnungen und Konvertierungen dienen der allgemeinen Information; Genauigkeit und Verfügbarkeit sind nicht garantiert. Schädigen Sie keine Dritten und verletzen Sie keine Rechte. Zwingende Verbraucherrechte bleiben unberührt.',
'fr':'Utilisez uniquement des fichiers que vous possédez ou êtes autorisé à traiter. Conservez les originaux et vérifiez les résultats. Les calculs et conversions sont informatifs ; leur exactitude et leur disponibilité ne sont pas garanties. Ne portez pas atteinte aux droits d’autrui. Les droits impératifs des consommateurs restent applicables.',
'es':'Usa solo archivos propios o autorizados. Conserva los originales y verifica los resultados. Los cálculos y conversiones son informativos; no se garantiza su exactitud ni disponibilidad. No dañes a terceros ni vulneres sus derechos. Se mantienen los derechos imperativos del consumidor.',
'pt':'Use apenas arquivos próprios ou autorizados. Guarde os originais e verifique os resultados. Cálculos e conversões são informativos; não há garantia de precisão ou disponibilidade. Não prejudique terceiros nem viole seus direitos. Os direitos obrigatórios do consumidor permanecem válidos.',
'it':'Usa solo file tuoi o autorizzati. Conserva gli originali e verifica i risultati. Calcoli e conversioni sono informativi; accuratezza e disponibilità non sono garantite. Non danneggiare terzi né violarne i diritti. Restano salvi i diritti inderogabili dei consumatori.',
'ar':'استخدم فقط الملفات التي تملكها أو لديك إذن بمعالجتها. احتفظ بالأصول وتحقق من النتائج. الحسابات والتحويلات للمعلومات العامة ولا نضمن دقتها أو توفرها. لا تضر بالآخرين أو تنتهك حقوقهم. تظل حقوق المستهلك الإلزامية محفوظة.',
'ru':'Используйте только собственные файлы или файлы, которые разрешено обрабатывать. Сохраняйте оригиналы и проверяйте результаты. Расчёты и преобразования носят информационный характер; точность и доступность не гарантируются. Не причиняйте вреда другим и не нарушайте их права. Обязательные права потребителей сохраняются.',
'hi':'केवल अपनी या अधिकृत फ़ाइलें इस्तेमाल करें। मूल फ़ाइलें रखें और परिणामों की जाँच करें। गणना और रूपांतरण सामान्य जानकारी के लिए हैं; सटीकता और उपलब्धता की गारंटी नहीं है। दूसरों को नुकसान न पहुँचाएँ या उनके अधिकारों का उल्लंघन न करें। अनिवार्य उपभोक्ता अधिकार अप्रभावित रहते हैं।'}
CONTACT={
'en':'For support, report the tool name, browser and error message. Do not send passwords, private files or confidential input.',
'tr':'Destek için araç adını, tarayıcıyı ve hata mesajını bildirin. Parola, özel dosya veya gizli girdi göndermeyin.',
'de':'Nennen Sie bei Supportanfragen Werkzeug, Browser und Fehlermeldung. Senden Sie keine Passwörter, privaten Dateien oder vertraulichen Eingaben.',
'fr':'Pour obtenir de l’aide, indiquez l’outil, le navigateur et le message d’erreur. N’envoyez ni mots de passe, ni fichiers privés, ni données confidentielles.',
'es':'Para solicitar ayuda, indica la herramienta, el navegador y el error. No envíes contraseñas, archivos privados ni datos confidenciales.',
'pt':'Para suporte, informe ferramenta, navegador e erro. Não envie senhas, arquivos privados ou dados confidenciais.',
'it':'Per assistenza indica strumento, browser ed errore. Non inviare password, file privati o dati riservati.',
'ar':'للدعم، اذكر اسم الأداة والمتصفح ورسالة الخطأ. لا ترسل كلمات مرور أو ملفات خاصة أو بيانات سرية.',
'ru':'Для поддержки укажите инструмент, браузер и ошибку. Не отправляйте пароли, личные файлы или конфиденциальные данные.',
'hi':'सहायता के लिए टूल, ब्राउज़र और त्रुटि संदेश बताएं। पासवर्ड, निजी फ़ाइलें या गोपनीय इनपुट न भेजें।'}

def add_pages(out,domain=None,publish=False,operator=None,contact=None,full_local=False):
 out=Path(out);e=escape
 for f in out.glob('*.html'):
  s=f.read_text();lang=re.search(r'<html[^>]*\blang="([a-z]+)"',s);lang=lang[1] if lang and lang[1] in LABELS else 'en';labels=LABELS[lang]
  links=f' · <a href="terms.html?lang={lang}">{e(labels[0])}</a> · <a href="contact.html?lang={lang}">{e(labels[1])}</a>'
  if '</footer>' in s:s=s.replace('</footer>',links+'</footer>',1)
  else:s=s.replace('</body>',f'<footer>{links[3:]}</footer></body>',1)
  f.write_text(s)
 # New pages deliberately stay noindex until operator reviews policy and translations.
 for kind,idx,table in [('terms',0,TERMS),('contact',1,CONTACT)]:
  opts=''.join(f'<option value="{l}">{l.upper()}</option>' for l in LABELS)
  sections=''.join(f'<section data-policy-lang="{l}" lang="{l}"'+(' hidden' if l!='en' else '')+f'><h1>{e(labels[idx])}</h1><p>{e(table[l])}</p></section>' for l,labels in LABELS.items())
  block=f'<p>{e(operator)} · <a href="mailto:{e(contact,quote=True)}">{e(contact)}</a></p>' if publish else '<p lang="en">Preview: public operator and support email are not configured.</p><p lang="tr">Önizleme: işletmeci ve destek e-postası henüz ayarlanmadı.</p>'
  canonical=f'<link rel="canonical" href="{e(domain+"/"+kind+".html",quote=True)}">' if domain else ''
  (out/(kind+'.html')).write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>{LABELS["en"][idx]} | NovaTools</title>{canonical}<link rel="stylesheet" href="style.css"></head><body><header><b><a id="policy-home" href="index.html">NovaTools</a></b></header><main class="tool-shell"><section class="tool-panel"><label for="policy-language">Language / Dil</label><select id="policy-language">{opts}</select>{sections}{block}<p><a href="privacy.html">Privacy / Gizlilik</a></p></section></main><script src="policy-ui.js" defer></script><script src="v12-theme.js" defer></script></body></html>')
 # Preference reset only clears NovaTools-owned keys; not a consent manager.
 p=out/'privacy.html';s=p.read_text();s=s.replace('</main>','<section class="tool-guide"><button type="button" id="reset-preferences">Clear saved preferences</button><p id="reset-status" role="status" aria-live="polite"></p></section></main>',1).replace('</body>','<script src="preferences.js" defer></script></body>');p.write_text(s)
 import json
 (out/'preferences.js').write_text('const novaPrefLabels='+json.dumps(LABELS,ensure_ascii=False)+';\n'+(Path(__file__).parent/'preferences.js').read_text())
