"use client";

// Locales for the Phase 3 flows (D47): French and Tunisian Arabic (RTL). The rest of the app stays English.
// The choice is remembered on this device; no server round trip.

import { useSyncExternalStore } from "react";

export type Locale = "fr" | "ar-TN";
const KEY = "inclusion.locale";
const EVENT = "inclusion-locale";

function subscribe(cb: () => void) {
  window.addEventListener("storage", cb);
  window.addEventListener(EVENT, cb);
  return () => { window.removeEventListener("storage", cb); window.removeEventListener(EVENT, cb); };
}
function read(): Locale {
  try { return window.localStorage.getItem(KEY) === "ar-TN" ? "ar-TN" : "fr"; } catch { return "fr"; }
}

export function useLocale(): [Locale, (l: Locale) => void] {
  const locale = useSyncExternalStore(subscribe, read, () => "fr" as Locale);
  const set = (l: Locale) => {
    try { window.localStorage.setItem(KEY, l); } catch { /* storage blocked: keep for this view */ }
    window.dispatchEvent(new Event(EVENT));
  };
  return [locale, set];
}

export const dirOf = (l: Locale) => (l === "ar-TN" ? "rtl" : "ltr");
export const langOf = (l: Locale) => (l === "ar-TN" ? "ar-TN" : "fr");

type Dict = Record<string, string>;
const FR: Dict = {
  // shared
  "lang.fr": "Français", "lang.ar": "تونسي", "lang.label": "Langue",
  "dt": "DT", "cancel": "Annuler", "retry": "Réessayer", "back_history": "Historique",
  // voice: record
  "voice.title": "Enregistrer mon activité",
  "voice.intro": "Dites simplement ce que vous avez vendu, acheté ou payé. Nous préparons les lignes, vous vérifiez.",
  "voice.prompt": "Qu'avez-vous vendu aujourd'hui ? Et qu'avez-vous acheté ?",
  "voice.privacy": "Votre enregistrement est envoyé au service d'IA configuré pour être écouté, puis il est supprimé. Rien n'est ajouté à votre historique avant votre confirmation. Utilisez des exemples fictifs dans cette démo.",
  "voice.start": "Commencer l'enregistrement", "voice.stop": "Arrêter", "voice.limit": "Jusqu'à {s} secondes.",
  "voice.asking": "Autorisez le micro dans la fenêtre du navigateur…",
  "voice.recording": "Enregistrement en cours", "voice.listen": "Réécouter votre enregistrement",
  "voice.send": "Envoyer pour vérification", "voice.rerecord": "Réenregistrer",
  "voice.or": "Autres façons d'ajouter une activité", "voice.upload": "Envoyer un fichier audio",
  "voice.type": "L'écrire à la place", "voice.scan": "Scanner un document",
  "voice.reading1": "Envoi de l'enregistrement…", "voice.reading2": "Écoute de vos activités…",
  "voice.reading3": "Préparation de la vérification…",
  "voice.reading_note": "Cela peut prendre jusqu'à une minute. Rien n'est enregistré avant votre confirmation.",
  "voice.cancelled": "Annulé. Rien n'a été enregistré.",
  "err.denied": "Le micro est bloqué. Autorisez-le dans les réglages du navigateur, ou envoyez un fichier audio.",
  "err.nomic": "Aucun micro n'a été trouvé. Branchez-en un, ou envoyez un fichier audio.",
  "err.micbusy": "Le micro est utilisé par une autre application. Fermez-la, ou envoyez un fichier audio.",
  "err.unsupported": "Ce navigateur ne peut pas enregistrer ici. Envoyez un fichier audio, ou écrivez l'activité.",
  "err.insecure": "L'enregistrement nécessite une connexion sécurisée (https ou localhost). Envoyez un fichier audio.",
  "err.empty": "L'enregistrement est vide ou trop court. Réessayez en parlant quelques secondes.",
  "err.too_long": "L'enregistrement est trop long. Gardez-le sous une minute.",
  "err.format": "Ce format audio n'est pas pris en charge. Utilisez WebM, Ogg, M4A, MP3 ou WAV.",
  "err.unavailable": "La lecture vocale n'est pas disponible pour le moment. Écrivez l'activité ou scannez un document.",
  "err.busy": "Le service est très sollicité. Réessayez dans une minute.",
  "err.limit": "Trop d'enregistrements cette heure-ci. Réessayez plus tard.",
  "err.network": "Impossible de joindre Inclusion. Vérifiez votre connexion et réessayez.",
  "err.generic": "Nous n'avons pas pu lire cet enregistrement. Réessayez, ou écrivez l'activité.",
  // voice: review
  "review.title": "Vérifiez vos activités",
  "review.intro": "Corrigez ce qui est faux, puis confirmez. Rien n'est ajouté avant votre confirmation.",
  "review.heard": "Ce que nous avons entendu", "review.none": "Nous n'avons trouvé aucune activité terminée dans cet enregistrement.",
  "review.include": "Ajouter cette activité", "review.remove": "Retirer cette ligne", "review.removed": "Retirée", "review.undo": "Garder cette ligne",
  "review.saved": "Déjà enregistrée", "review.what": "De quoi s'agit-il ?", "review.amount": "Montant (DT)",
  "review.kind": "Type d'activité", "review.direction": "Argent", "review.in": "Entré (reçu)", "review.out": "Sorti (payé)",
  "review.status": "Est-ce payé ?", "review.paid": "Payé", "review.unpaid": "Pas encore payé", "review.partial": "Payé en partie",
  "review.paid_amount": "Montant déjà payé (DT)", "review.left": "Reste à payer : {amount}",
  "review.date": "Date", "review.date_today": "Oui, c'était aujourd'hui ({date})", "review.who": "Avec qui ? (facultatif)",
  "review.more": "Plus de détails", "review.dup": "Ceci est peut-être déjà dans votre historique :",
  "review.dup_skip": "C'est la même chose : ne pas l'ajouter", "review.bill": "Pour quelle facture ?",
  "review.bill_none": "Aucune / je ne sais pas", "review.confirm": "Confirmer et enregistrer ({n})",
  "review.nothing_selected": "Cochez au moins une activité, ou retirez les lignes inutiles.",
  "review.self_reported": "Ces lignes sont des informations que vous donnez (déclaration). Elles ne déplacent jamais d'argent dans votre portefeuille.",
  "review.left_count": "{n} activité(s) restent à vérifier dans cet enregistrement.",
  "review.delete": "Supprimer cet enregistrement", "review.waiting": "Enregistrements à vérifier",
  "review.no_waiting": "Aucun enregistrement à vérifier.", "review.record_new": "Nouvel enregistrement",
  "review.fix": "Certaines lignes demandent une réponse. Regardez les questions dans les cartes.",
  "review.check": "Vérifier", "review.model_q": "Question du service",
  // kinds
  "kind.sale": "Vente", "kind.purchase": "Achat de marchandise", "kind.expense": "Dépense (transport, loyer…)",
  "kind.supplier_payment": "Paiement à un fournisseur", "kind.customer_payment": "Paiement reçu d'un client",
  "kind.deposit": "Acompte d'un client", "kind.loan": "Prêt (emprunt ou remboursement)", "kind.transfer": "Transfert (famille, amis)",
  "kind.savings": "Épargne", "kind.other": "Autre", "kind.unknown": "À préciser",
  // blocking questions
  "q.kind_unknown": "Choisissez le type d'activité.", "q.direction_unknown": "L'argent est-il entré ou sorti ?",
  "q.amount_missing": "Quel est le montant ? Écrivez-le en dinars.",
  "q.amount_unit": "Vous avez dit « {phrase} ». Est-ce bien {amount} ?", "q.amount_unit_yes": "Oui, c'est bien {amount}",
  "q.amount_doubt": "Le montant n'est pas sûr (« {phrase} »). Écrivez le bon montant.",
  "q.status_unknown": "Est-ce payé, pas encore payé, ou payé en partie ?",
  "q.partial_incomplete": "Combien a déjà été payé ?", "q.partial_mismatch": "Le payé et le reste ne font pas le total. Corrigez les montants.",
  "q.date_missing": "Quelle est la date ?", "q.date_invalid": "La date n'est pas valide.",
  "q.date_future": "Cette date est dans le futur. Un projet ne peut pas être enregistré avant qu'il arrive.",
  "q.date_unconfirmed": "Aucune date n'a été dite. Est-ce aujourd'hui ?",
  // learn
  "learn.title": "Défi 30 jours", "learn.intro": "Une petite leçon d'argent par jour, en une minute.",
  "learn.terms_title": "Comment ça marche",
  "learn.t1": "Une leçon comptée par jour (heure de Tunis). Une mauvaise réponse peut être réessayée.",
  "learn.t2": "Vous ratez un jour ? Votre progression reste : le défi prend juste plus de temps.",
  "learn.t3": "10 points par jour, des badges à 7, 14 et 21 jours.",
  "learn.t4": "Après 30 jours différents : 5 DT offerts par un sponsor (argent simulé), une seule fois, si le budget est disponible.",
  "learn.t5": "Aucun achat, dépôt ou prêt n'est demandé. Les points ne changent jamais votre évaluation financière.",
  "learn.funded": "Le budget du sponsor est disponible.", "learn.unfunded": "Le budget du sponsor est épuisé pour le moment : les points restent, la récompense sera marquée en attente.",
  "learn.start": "Commencer le défi", "learn.day": "Jour {n} sur {total}", "learn.lesson": "Leçon du jour",
  "learn.check": "Vérifier ma réponse", "learn.choose": "Choisissez une réponse.",
  "learn.right": "Bravo, c'est juste !", "learn.points": "+{n} points", "learn.wrong": "Pas tout à fait. Relisez l'indice et réessayez.",
  "learn.hint": "Indice", "learn.try_again": "Réessayer",
  "learn.done_today": "Leçon du jour terminée. Revenez demain pour le jour {n}.",
  "learn.finished": "Défi terminé : 30 jours sur 30 !", "learn.milestone": "Badge débloqué : {n} jours !",
  "learn.reward_issued": "5 DT ajoutés à votre portefeuille (argent simulé du sponsor).",
  "learn.reward_unfunded": "Récompense gagnée, en attente du budget du sponsor. Elle sera versée une seule fois.",
  "learn.reward_pending": "Récompense en cours de versement.",
  "learn.practice": "S'entraîner sur les 30 leçons", "learn.practice_note": "Entraînement : pas de points ni de récompense.",
  "learn.other": "Autres leçons (anglais)", "learn.badges": "Badges", "learn.xp": "{n} points gagnés",
  "learn.practice_title": "S'entraîner", "learn.practice_intro": "Toutes les leçons, autant de fois que vous voulez. Pas de points.",
  "learn.pick": "Choisissez une leçon", "learn.next": "Leçon suivante", "learn.list": "Toutes les leçons",
  "learn.not_running": "Le défi n'est pas disponible pour le moment.",
};
const AR: Dict = {
  "lang.fr": "Français", "lang.ar": "تونسي", "lang.label": "اللغة",
  "dt": "د", "cancel": "إلغاء", "retry": "عاود", "back_history": "السجل",
  "voice.title": "احكي على نهارك",
  "voice.intro": "قول كان شنوة بعت، شنوة شريت ولا شنوة خلصت. أحنا نحضّرو السطور وإنتي تثبّت.",
  "voice.prompt": "شنوة بعت اليوم؟ وشنوة شريت؟",
  "voice.privacy": "التسجيل يتبعث لخدمة الذكاء الاصطناعي باش تسمعو، ومن بعد يتفسخ. حتى شي ما يتزاد للسجل متاعك قبل ما تأكّد. استعمل أمثلة خيالية في الديمو.",
  "voice.start": "إبدا التسجيل", "voice.stop": "وقّف", "voice.limit": "حتى لـ {s} ثانية.",
  "voice.asking": "اسمح للميكرو في نافذة المتصفح…",
  "voice.recording": "التسجيل خدام", "voice.listen": "اسمع التسجيل متاعك",
  "voice.send": "ابعث باش نثبتو", "voice.rerecord": "عاود سجّل",
  "voice.or": "طرق أخرى باش تزيد نشاط", "voice.upload": "ابعث ملف صوتي",
  "voice.type": "اكتبو بيدك", "voice.scan": "صوّر وثيقة",
  "voice.reading1": "قاعدين نبعثو التسجيل…", "voice.reading2": "قاعدين نسمعو النشاطات متاعك…",
  "voice.reading3": "قاعدين نحضّرو المراجعة…",
  "voice.reading_note": "ينجم ياخذ حتى دقيقة. حتى شي ما يتسجّل قبل ما تأكّد.",
  "voice.cancelled": "تلغى. حتى شي ما تسجّل.",
  "err.denied": "الميكرو مسكّر. حلّو من إعدادات المتصفح، ولا ابعث ملف صوتي.",
  "err.nomic": "ما لقيناش ميكرو. ركّب واحد، ولا ابعث ملف صوتي.",
  "err.micbusy": "الميكرو مستعمل في تطبيق آخر. سكّرو، ولا ابعث ملف صوتي.",
  "err.unsupported": "المتصفح هذا ما ينجمش يسجّل هوني. ابعث ملف صوتي ولا اكتب النشاط.",
  "err.insecure": "التسجيل يحب اتصال آمن (https ولا localhost). ابعث ملف صوتي.",
  "err.empty": "التسجيل فارغ ولا قصير برشا. عاود واحكي شوية ثواني.",
  "err.too_long": "التسجيل طويل برشا. خليه أقل من دقيقة.",
  "err.format": "نوع الملف الصوتي هذا موش مقبول. استعمل WebM ولا Ogg ولا M4A ولا MP3 ولا WAV.",
  "err.unavailable": "قراية الصوت موش متوفرة توا. اكتب النشاط ولا صوّر وثيقة.",
  "err.busy": "الخدمة عليها برشا طلبات. عاود بعد دقيقة.",
  "err.limit": "برشا تسجيلات في الساعة هاذي. عاود من بعد.",
  "err.network": "ما نجمناش نوصلو لـ Inclusion. ثبّت في الكونكسيون وعاود.",
  "err.generic": "ما نجمناش نقراو التسجيل هذا. عاود، ولا اكتب النشاط.",
  "review.title": "ثبّت في النشاطات متاعك",
  "review.intro": "صلّح اللي موش صحيح ومن بعد أكّد. حتى شي ما يتزاد قبل ما تأكّد.",
  "review.heard": "شنوة سمعنا", "review.none": "ما لقينا حتى نشاط كمل في التسجيل هذا.",
  "review.include": "زيد النشاط هذا", "review.remove": "نحّي السطر هذا", "review.removed": "تنحّى", "review.undo": "خلّي السطر",
  "review.saved": "تسجّل قبل", "review.what": "شنوة هو؟", "review.amount": "المبلغ (دينار)",
  "review.kind": "نوع النشاط", "review.direction": "الفلوس", "review.in": "دخلت (قبضت)", "review.out": "خرجت (خلصت)",
  "review.status": "تخلّص؟", "review.paid": "تخلّص", "review.unpaid": "مازال ما تخلّصش", "review.partial": "تخلّص شطرو",
  "review.paid_amount": "قداش تخلّص (دينار)", "review.left": "الباقي: {amount}",
  "review.date": "التاريخ", "review.date_today": "إيه، كان اليوم ({date})", "review.who": "مع شكون؟ (اختياري)",
  "review.more": "تفاصيل أكثر", "review.dup": "ينجم يكون هذا موجود قبل في السجل متاعك:",
  "review.dup_skip": "هو بيدو: ما تزيدوش", "review.bill": "لأنا فاتورة؟",
  "review.bill_none": "حتى وحدة / ما نعرفش", "review.confirm": "أكّد وسجّل ({n})",
  "review.nothing_selected": "اختار نشاط واحد على الأقل، ولا نحّي السطور اللي ما تلزمش.",
  "review.self_reported": "السطور هاذي معلومات تعطيها إنتي (تصريح). عمرها ما تحرّك فلوس في المحفظة متاعك.",
  "review.left_count": "باقي {n} نشاط لازم تثبّت فيهم في التسجيل هذا.",
  "review.delete": "افسخ التسجيل هذا", "review.waiting": "تسجيلات لازم تثبّت فيها",
  "review.no_waiting": "ما فما حتى تسجيل لازم تثبّت فيه.", "review.record_new": "تسجيل جديد",
  "review.fix": "فما سطور تستنّى جواب. شوف الأسئلة في البطاقات.",
  "review.check": "ثبّت", "review.model_q": "سؤال من الخدمة",
  "kind.sale": "بيع", "kind.purchase": "شرية سلعة", "kind.expense": "مصروف (ترانسبور، كراء…)",
  "kind.supplier_payment": "خلاص لفورنيسور", "kind.customer_payment": "خلاص من حريف",
  "kind.deposit": "عربون من حريف", "kind.loan": "سلفة (تسلّف ولا رجّع)", "kind.transfer": "تحويل (عايلة، صحاب)",
  "kind.savings": "توفير", "kind.other": "حاجة أخرى", "kind.unknown": "لازم توضّح",
  "q.kind_unknown": "اختار نوع النشاط.", "q.direction_unknown": "الفلوس دخلت ولا خرجت؟",
  "q.amount_missing": "قداش المبلغ؟ اكتبو بالدينار.",
  "q.amount_unit": "قلت « {phrase} ». يعني {amount}؟", "q.amount_unit_yes": "إيه، {amount}",
  "q.amount_doubt": "المبلغ موش متأكد منو (« {phrase} »). اكتب المبلغ الصحيح.",
  "q.status_unknown": "تخلّص، مازال ما تخلّصش، ولا تخلّص شطرو؟",
  "q.partial_incomplete": "قداش تخلّص لتوا؟", "q.partial_mismatch": "اللي تخلّص والباقي ما يعطيوش المجموع. صلّح المبالغ.",
  "q.date_missing": "شنوة التاريخ؟", "q.date_invalid": "التاريخ موش صحيح.",
  "q.date_future": "التاريخ هذا في المستقبل. البرنامج ما يتسجّلش قبل ما يصير.",
  "q.date_unconfirmed": "ما قلتش تاريخ. كان اليوم؟",
  "learn.title": "تحدّي 30 يوم", "learn.intro": "درس صغير على الفلوس كل يوم، في دقيقة.",
  "learn.terms_title": "كيفاش يخدم",
  "learn.t1": "درس واحد يتحسب في النهار (بتوقيت تونس). الإجابة الغالطة تنجم تعاودها.",
  "learn.t2": "فاتك نهار؟ التقدّم متاعك يبقى، التحدّي ياخذ وقت أكثر برك.",
  "learn.t3": "10 نقاط في النهار، وبادجات في 7 و14 و21 يوم.",
  "learn.t4": "بعد 30 يوم مختلفين: 5 دينار من سبونسور (فلوس تجريبية)، مرة وحدة، كان الميزانية موجودة.",
  "learn.t5": "ما تحتاجش تشري ولا تحط فلوس ولا تتسلّف. النقاط عمرها ما تبدّل التقييم المالي متاعك.",
  "learn.funded": "ميزانية السبونسور موجودة.", "learn.unfunded": "ميزانية السبونسور كملت توا: النقاط تبقى، والمكافأة تتسجّل في الانتظار.",
  "learn.start": "إبدا التحدّي", "learn.day": "النهار {n} من {total}", "learn.lesson": "درس اليوم",
  "learn.check": "ثبّت الإجابة", "learn.choose": "اختار إجابة.",
  "learn.right": "برافو، صحيح!", "learn.points": "+{n} نقطة", "learn.wrong": "موش بالضبط. اقرا التلميح وعاود.",
  "learn.hint": "تلميح", "learn.try_again": "عاود",
  "learn.done_today": "كمّلت درس اليوم. ارجع غدوة للنهار {n}.",
  "learn.finished": "كمّلت التحدّي: 30 يوم من 30!", "learn.milestone": "ربحت بادج: {n} يوم!",
  "learn.reward_issued": "5 دينار تزادو للمحفظة متاعك (فلوس تجريبية من السبونسور).",
  "learn.reward_unfunded": "ربحت المكافأة، تستنّى ميزانية السبونسور. تتخلّص مرة وحدة برك.",
  "learn.reward_pending": "المكافأة في الطريق.",
  "learn.practice": "تمرّن على الـ30 درس", "learn.practice_note": "تمرين: ما فماش نقاط ولا مكافأة.",
  "learn.other": "دروس أخرى (بالإنجليزية)", "learn.badges": "البادجات", "learn.xp": "ربحت {n} نقطة",
  "learn.practice_title": "تمرّن", "learn.practice_intro": "الدروس الكل، قد ما تحب. بلاش نقاط.",
  "learn.pick": "اختار درس", "learn.next": "الدرس اللي بعدو", "learn.list": "الدروس الكل",
  "learn.not_running": "التحدّي موش متوفر توا.",
};

export function t(locale: Locale, key: string, params: Record<string, string | number> = {}): string {
  const s = (locale === "ar-TN" ? AR : FR)[key] ?? FR[key] ?? key;
  return s.replace(/\{(\w+)\}/g, (_, k) => String(params[k] ?? ""));
}

/** Seed content is stored per locale ("fr" | "ar-TN"). */
export function pick(text: Record<string, string> | null | undefined, locale: Locale): string {
  if (!text) return "";
  return text[locale] ?? text.fr ?? Object.values(text)[0] ?? "";
}
