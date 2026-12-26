import type { Hazard, Lang, LocationId, ScenarioKey } from '../types/api';

export interface TranslationStatus {
  label: string;
  reviewed: boolean;
}

export const TRANSLATION_STATUS: Record<Lang, TranslationStatus> = {
  en: { label: 'English (primary UI)', reviewed: true },
  hi: { label: 'हिन्दी (draft UI labels — review recommended)', reviewed: false },
  te: { label: 'తెలుగు (draft UI labels — review recommended)', reviewed: false },
};

export const LANG_LOCALE: Record<Lang, string> = {
  en: 'en-IN',
  hi: 'hi-IN',
  te: 'te-IN',
};

export const HAZARD_LABELS: Record<Lang, Record<Hazard, string>> = {
  en: {
    flood: 'Flood',
    cyclone: 'Cyclone',
    earthquake: 'Earthquake',
    fire: 'Fire (domestic / wildfire)',
    landslide: 'Landslide',
    severe_storm: 'Severe storm',
  },
  hi: {
    flood: 'बाढ़',
    cyclone: 'चक्रवात',
    earthquake: 'भूकंप',
    fire: 'आग (घरेलू / जंगल)',
    landslide: 'भूस्खलन',
    severe_storm: 'तेज़ तूफ़ान',
  },
  te: {
    flood: 'వరద',
    cyclone: 'తుఫాను',
    earthquake: 'భూకంపం',
    fire: 'అగ్ని ప్రమాదం (గృహ / అడవి)',
    landslide: 'కొండచరియలు విరిగిపడటం',
    severe_storm: 'భారీ తుఫాను',
  },
};

export const LOCATION_LABELS: Record<Lang, Record<LocationId, string>> = {
  en: {
    'IN-AP-VSKP': 'Visakhapatnam (AP)',
    'IN-TS-HYD': 'Hyderabad (TS)',
    'IN-GENERAL': 'General (India)',
  },
  hi: {
    'IN-AP-VSKP': 'विशाखापट्टनम (आं.प्र.)',
    'IN-TS-HYD': 'हैदराबाद (तेलंगाना)',
    'IN-GENERAL': 'सामान्य (भारत)',
  },
  te: {
    'IN-AP-VSKP': 'విశాఖపట్నం (ఆం.ప్ర.)',
    'IN-TS-HYD': 'హైదరాబాద్ (తెలంగాణ)',
    'IN-GENERAL': 'సాధారణం (భారతదేశం)',
  },
};

export const SCENARIO_LABELS: Record<
  Lang,
  Record<ScenarioKey, { title: string; assumption: string; event: string; question: string }>
> = {
  en: {
    network: {
      title: 'Network interruption',
      assumption: 'Mobile network or SMS check-in stops working',
      event:
        'Fictional exercise event: Cell towers lose power after heavy rain. Normal SMS and calls are unreliable.',
      question:
        'Have household members agreed on how to share status if mobile networks and SMS are down?',
    },
    contact: {
      title: 'Unavailable contact',
      assumption: 'Primary contact cannot be reached',
      event:
        'Fictional exercise event: Your primary emergency contact is traveling with an uncharged phone.',
      question:
        'Who is the recorded backup contact, and is their number different from the primary contact?',
    },
    place: {
      title: 'Unusable meeting point',
      assumption: 'Usual meeting point cannot be accessed',
      event:
        'Fictional exercise event: Access to your usual meeting point is blocked due to waterlogging or debris.',
      question:
        'Do you have a distinct alternate meeting point recorded if the usual one is blocked?',
    },
  },
  hi: {
    network: {
      title: 'नेटवर्क बाधित',
      assumption: 'मोबाइल नेटवर्क या SMS काम करना बंद कर देता है',
      event:
        'काल्पनिक अभ्यास घटना: भारी बारिश के बाद मोबाइल टावर बंद हैं। सामान्य SMS और कॉल अविश्वसनीय हैं।',
      question:
        'क्या परिवार ने तय किया है कि मोबाइल नेटवर्क और SMS बंद होने पर हाल कैसे साझा करेंगे?',
    },
    contact: {
      title: 'संपर्क अनुपलब्ध',
      assumption: 'प्राथमिक संपर्क तक नहीं पहुँचा जा सकता',
      event:
        'काल्पनिक अभ्यास घटना: आपका प्राथमिक आपातकालीन संपर्क यात्रा में है और फ़ोन की बैटरी समाप्त है।',
      question:
        'दर्ज किया गया वैकल्पिक संपर्क कौन है, और क्या उनका नंबर प्राथमिक संपर्क से अलग है?',
    },
    place: {
      title: 'मिलने का स्थान अनुपलब्ध',
      assumption: 'सामान्य मिलने के स्थान तक नहीं पहुँचा जा सकता',
      event:
        'काल्पनिक अभ्यास घटना: जलभराव या मलबे के कारण सामान्य मिलने का स्थान बंद है।',
      question:
        'यदि सामान्य स्थान बंद हो, तो क्या आपके पास कोई अलग वैकल्पिक स्थान दर्ज है?',
    },
  },
  te: {
    network: {
      title: 'నెట్‌వర్క్ అంతరాయం',
      assumption: 'మొబైల్ నెట్‌వర్క్ లేదా SMS పనిచేయడం ఆగిపోతుంది',
      event:
        'కల్పిత అభ్యాస సంఘటన: భారీ వర్షం వల్ల సెల్ టవర్లు ఆగిపోయాయి. సాధారణ SMS మరియు కాల్స్ పనిచేయడం లేదు.',
      question:
        'మొబైల్ నెట్‌వర్క్ మరియు SMS లేనప్పుడు సమాచారం ఎలా పంచుకోవాలో కుటుంబం నిర్ణయించిందా?',
    },
    contact: {
      title: 'సంప్రదింపు వ్యక్తి అందుబాటులో లేరు',
      assumption: 'ప్రాథమిక సంప్రదింపు వ్యక్తిని చేరుకోలేము',
      event:
        'కల్పిత అభ్యాస సంఘటన: మీ ప్రాథమిక సంప్రదింపు వ్యక్తి ప్రయాణంలో ఉన్నారు, ఫోన్ బ్యాటరీ అయిపోయింది.',
      question:
        'నమోదు చేసిన ప్రత్యామ్నాయ సంప్రదింపు వ్యక్తి ఎవరు, వారి నంబర్ ప్రాథమిక నంబర్ కంటే భిన్నంగా ఉందా?',
    },
    place: {
      title: 'కలిసే ప్రదేశం అందుబాటులో లేదు',
      assumption: 'సాధారణ కలిసే ప్రదేశానికి చేరుకోలేము',
      event:
        'కల్పిత అభ్యాస సంఘటన: నీరు నిలిచిపోవడం లేదా శిథిలాల వల్ల సాధారణ ప్రదేశం మూసివేయబడింది.',
      question:
        'సాధారణ ప్రదేశం మూసివేస్తే, వేరే ప్రత్యామ్నాయ ప్రదేశం నమోదు చేయబడిందా?',
    },
  },
};

export interface UiStrings {
  appName: string;
  officialBadge: string;
  practiceBadge: string;
  urgentHelp: string;
  navPlan: string;
  navCheck: string;
  navGuide: string;
  navChat: string;
  practiceWithFamily: string;
  runDrill: string;
  exitPractice: string;
  recallMode: string;
  reviewAgreed: string;
  notAgreedYet: string;
  skip: string;
  selfReported: string;
  screenShareWarning: string;
  offlineSavedTitle: string;
  saveOffline: string;
  removeOffline: string;
  pushToTalk: string;
  readAloud: string;
  stopSpeech: string;
  pauseSpeech: string;
  resumeSpeech: string;
  qrTitle: string;
  checkMyKit: string;
  checkClaim: string;
  simplifyPdf: string;
  inventoryTitle: string;
  budgetTitle: string;
  expiryTitle: string;
  missingDate: string;
  labelWarning: string;
}

export const NAV_COPY: Record<
  Lang,
  {
    home: string;
    prepare: string;
    learn: string;
    aiAssistant: string;
    emergencyHelp: string;
    signIn: string;
    askSaathi: string;
    myPlan: string;
    heroBadge: string;
    heroLine1: string;
    heroLine2: string;
    heroSubtitle: string;
    heroPrimaryCta: string;
    heroSecondaryCta: string;
    welcomeBack: string;
    dashboardSubtitle: string;
    createFirstPlan: string;
    continuePreparing: string;
    getStarted: string;
    officialAlerts: string;
    whatNeedsAttention: string;
    quickAccess: string;
    settingsTitle: string;
  }
> = {
  en: {
    home: 'Home',
    prepare: 'Prepare',
    learn: 'Learn',
    aiAssistant: 'AI Assistant',
    emergencyHelp: 'Emergency help',
    signIn: 'Sign in',
    askSaathi: 'Ask Saathi',
    myPlan: 'My Plan',
    heroBadge: 'Your family preparedness companion',
    heroLine1: 'Be prepared.',
    heroLine2: 'Protect the people you love.',
    heroSubtitle:
      'Create a family emergency plan, understand disaster risks and get trusted guidance in one simple place.',
    heroPrimaryCta: 'Create my family plan',
    heroSecondaryCta: 'Explore safety guides',
    welcomeBack: 'Welcome back',
    dashboardSubtitle: 'Here is what you can do to prepare your family.',
    createFirstPlan: 'Let’s create your first emergency plan.',
    continuePreparing: 'Continue preparing your family.',
    getStarted: 'Get started',
    officialAlerts: 'Official alerts',
    whatNeedsAttention: 'What needs attention',
    quickAccess: 'Quick access',
    settingsTitle: 'Profile & settings',
  },
  hi: {
    home: 'होम',
    prepare: 'तैयारी',
    learn: 'सीखें',
    aiAssistant: 'AI सहायक',
    emergencyHelp: 'आपात सहायता',
    signIn: 'साइन इन',
    askSaathi: 'साथी से पूछें',
    myPlan: 'मेरी योजना',
    heroBadge: 'आपके परिवार का सुरक्षा साथी',
    heroLine1: 'तैयार रहें।',
    heroLine2: 'अपने अपनों की सुरक्षा करें।',
    heroSubtitle:
      'एक सरल स्थान पर परिवार की आपात योजना बनाएँ, आपदा सुरक्षा कदम समझें और भरोसेमंद जानकारी पाएँ।',
    heroPrimaryCta: 'मेरी पारिवारिक योजना बनाएँ',
    heroSecondaryCta: 'सुरक्षा गाइड देखें',
    welcomeBack: 'वापसी पर स्वागत है',
    dashboardSubtitle: 'अपने परिवार की तैयारी के लिए आप यह कर सकते हैं।',
    createFirstPlan: 'आइए आपकी पहली आपात योजना बनाएँ।',
    continuePreparing: 'अपने परिवार की तैयारी जारी रखें।',
    getStarted: 'शुरू करें',
    officialAlerts: 'आधिकारिक अलर्ट',
    whatNeedsAttention: 'किस पर ध्यान दें',
    quickAccess: 'त्वरित पहुँच',
    settingsTitle: 'प्रोफ़ाइल और सेटिंग्स',
  },
  te: {
    home: 'హోమ్',
    prepare: 'సిద్ధత',
    learn: 'తెలుసుకోండి',
    aiAssistant: 'AI సహాయకుడు',
    emergencyHelp: 'అత్యవసర సహాయం',
    signIn: 'సైన్ ఇన్',
    askSaathi: 'సాథిని అడగండి',
    myPlan: 'నా ప్రణాళిక',
    heroBadge: 'మీ కుటుంబ భద్రతా సహచరుడు',
    heroLine1: 'సిద్ధంగా ఉండండి.',
    heroLine2: 'మీ ప్రియమైన వారిని రక్షించండి.',
    heroSubtitle:
      'ఒకే సులభమైన స్థలంలో కుటుంబ అత్యవసర ప్రణాళికను రూపొందించండి, విపత్తు జాగ్రత్తలను తెలుసుకోండి మరియు నమ్మకమైన మార్గదర్శకత్వం పొందండి.',
    heroPrimaryCta: 'నా కుటుంబ ప్రణాళికను రూపొందించండి',
    heroSecondaryCta: 'భద్రతా గైడ్‌లను చూడండి',
    welcomeBack: 'తిరిగి స్వాగతం',
    dashboardSubtitle: 'మీ కుటుంబాన్ని సిద్ధం చేయడానికి మీరు చేయగలిగేవి ఇక్కడ ఉన్నాయి.',
    createFirstPlan: 'మీ మొదటి అత్యవసర ప్రణాళికను రూపొందిద్దాం.',
    continuePreparing: 'మీ కుటుంబ సిద్ధతను కొనసాగించండి.',
    getStarted: 'ప్రారంభించండి',
    officialAlerts: 'అధికారిక హెచ్చరికలు',
    whatNeedsAttention: 'శ్రద్ధ వహించాల్సినవి',
    quickAccess: 'త్వరిత యాక్సెస్',
    settingsTitle: 'ప్రొఫైల్ & సెట్టింగ్‌లు',
  },
};

export const UI_STRINGS: Record<Lang, UiStrings> = {
  en: {
    appName: 'Saathi',
    officialBadge: 'Official info',
    practiceBadge: 'Practice only — not a live alert',
    urgentHelp: 'Official Alerts & Emergency Access',
    navPlan: 'My Plan',
    navCheck: 'Check information',
    navGuide: 'Guide & Offline',
    navChat: 'Chat & Voice',
    practiceWithFamily: 'Practice with my family',
    runDrill: 'Run drill',
    exitPractice: 'Exit practice',
    recallMode: 'Memory challenge (recall)',
    reviewAgreed: 'Review what we agreed',
    notAgreedYet: 'We have not agreed yet',
    skip: 'Skip',
    selfReported: 'Self-reported in this session',
    screenShareWarning:
      'Before sharing your screen, note that family names, meeting points, or plans may be visible.',
    offlineSavedTitle: 'Saved offline guides',
    saveOffline: 'Save guide offline',
    removeOffline: 'Remove',
    pushToTalk: 'Push to talk',
    readAloud: 'Read aloud',
    stopSpeech: 'Stop',
    pauseSpeech: 'Pause',
    resumeSpeech: 'Resume',
    qrTitle: 'Emergency card',
    checkMyKit: 'Scan my supplies',
    checkClaim: 'Check a forwarded message',
    simplifyPdf: 'Understand a document',
    inventoryTitle: 'My emergency supplies',
    budgetTitle: 'Plan my shopping budget',
    expiryTitle: 'Check expiry dates',
    missingDate: 'Missing expiry date',
    labelWarning:
      'Review original product labels and physical condition directly. This tracker never labels items safe to use.',
  },
  hi: {
    appName: 'साथी',
    officialBadge: 'आधिकारिक जानकारी',
    practiceBadge: 'केवल अभ्यास — वास्तविक चेतावनी नहीं',
    urgentHelp: 'आधिकारिक अलर्ट और आपातकालीन सहायता',
    navPlan: 'मेरी योजना',
    navCheck: 'जानकारी जाँचें',
    navGuide: 'गाइड और ऑफ़लाइन',
    navChat: 'चैट और आवाज़',
    practiceWithFamily: 'परिवार के साथ अभ्यास करें',
    runDrill: 'अभ्यास चलाएँ',
    exitPractice: 'अभ्यास से बाहर निकलें',
    recallMode: 'स्मृति चुनौती (याद करें)',
    reviewAgreed: 'जो तय किया उसकी समीक्षा करें',
    notAgreedYet: 'अभी तय नहीं हुआ है',
    skip: 'छोड़ें',
    selfReported: 'इस सत्र में स्वयं-रिपोर्ट किया गया',
    screenShareWarning:
      'स्क्रीन साझा करने से पहले ध्यान दें कि परिवार के नाम, मिलने के स्थान या योजना दिखाई दे सकती है।',
    offlineSavedTitle: 'ऑफ़लाइन सहेजी गई गाइड',
    saveOffline: 'गाइड ऑफ़लाइन सहेजें',
    removeOffline: 'हटाएँ',
    pushToTalk: 'बोलने के लिए दबाएँ',
    readAloud: 'ज़ोर से पढ़ें',
    stopSpeech: 'रोकें',
    pauseSpeech: 'विराम',
    resumeSpeech: 'जारी रखें',
    qrTitle: 'आपातकालीन QR कार्ड',
    checkMyKit: 'मेरी किट जाँचें',
    checkClaim: 'फ़ॉरवर्ड दावे की जाँच करें',
    simplifyPdf: 'सलाह PDF को सरल बनाएँ',
    inventoryTitle: 'इन्वेंटरी',
    budgetTitle: 'बजट योजनाकार',
    expiryTitle: 'समाप्ति तिथि ट्रैकर',
    missingDate: 'समाप्ति तिथि दर्ज नहीं',
    labelWarning:
      'कृपया उत्पाद के मूल लेबल और भौतिक स्थिति की स्वयं जाँच करें। यह ट्रैकर किसी भी वस्तु को सुरक्षित घोषित नहीं करता।',
  },
  te: {
    appName: 'సాథి',
    officialBadge: 'అధికారిక సమాచారం',
    practiceBadge: 'అభ్యాసం మాత్రమే — నిజమైన హెచ్చరిక కాదు',
    urgentHelp: 'అధికారిక హెచ్చరికలు & అత్యవసర సహాయం',
    navPlan: 'నా ప్రణాళిక',
    navCheck: 'సమాచారం తనిఖీ',
    navGuide: 'గైడ్ & ఆఫ్‌లైన్',
    navChat: 'చాట్ & వాయిస్',
    practiceWithFamily: 'కుటుంబంతో అభ్యాసం చేయండి',
    runDrill: 'అభ్యాసం ప్రారంభించండి',
    exitPractice: 'అభ్యాసం నుండి నిష్క్రమించండి',
    recallMode: 'జ్ఞాపకశక్తి సవాలు (గుర్తుతెచ్చుకోండి)',
    reviewAgreed: 'మేము నిర్ణయించినది సమీక్షించండి',
    notAgreedYet: 'మేము ఇంకా నిర్ణయించలేదు',
    skip: 'దాటవేయి',
    selfReported: 'ఈ సెషన్‌లో స్వయంగా నమోదు చేయబడింది',
    screenShareWarning:
      'స్క్రీన్ షేర్ చేసే ముందు కుటుంబ సభ్యుల పేర్లు, కలిసే ప్రదేశాలు లేదా ప్రణాళికలు కనిపించవచ్చని గమనించండి.',
    offlineSavedTitle: 'ఆఫ్‌లైన్‌లో సేవ్ చేసిన గైడ్‌లు',
    saveOffline: 'గైడ్‌ను ఆఫ్‌లైన్‌లో సేవ్ చేయండి',
    removeOffline: 'తొలగించు',
    pushToTalk: 'మాట్లాడటానికి నొక్కండి',
    readAloud: 'బిగ్గరగా చదువు',
    stopSpeech: 'ఆపు',
    pauseSpeech: 'విరామం',
    resumeSpeech: 'కొనసాగించు',
    qrTitle: 'అత్యవసర QR కార్డ్',
    checkMyKit: 'నా కిట్‌ను తనిఖీ చేయి',
    checkClaim: 'ఫార్వర్డ్ చేసిన సమాచారాన్ని తనిఖీ చేయి',
    simplifyPdf: 'సలహా PDF ను సులభతరం చేయి',
    inventoryTitle: 'ఇన్వెంటరీ',
    budgetTitle: 'బడ్జెట్ ప్లానర్',
    expiryTitle: 'గడువు తేదీ ట్రాకర్',
    missingDate: 'గడువు తేదీ లేదు',
    labelWarning:
      'ఉత్పత్తి లేబుల్ మరియు పరిస్థితిని స్వయంగా పరిశీలించండి. ఈ ట్రాకర్ ఏ వస్తువును సురక్షితమని ప్రకటించదు.',
  },
};
