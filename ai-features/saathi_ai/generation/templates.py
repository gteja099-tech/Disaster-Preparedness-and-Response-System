"""Deterministic localized templates (en, hi, te) for safe fallbacks and coaching."""

from __future__ import annotations

from typing import Any

FALLBACK_NOTICES: dict[str, dict[str, str]] = {
    "english_fallback": {
        "en": "Showing verified English guidance.",
        "hi": "सत्यापित हिंदी अनुवाद अभी उपलब्ध नहीं है (मानव समीक्षा लंबित)। आधिकारिक अंग्रेज़ी मार्गदर्शन दिखाया जा रहा है।",
        "te": "ధృవీకరించిన తెలుగు అనువాదం ప్రస్తుతం అందుబాటులో లేదు (సమీక్ష పెండింగ్‌లో ఉంది). అధికారిక ఆంగ్ల మార్గదర్శకాలు చూపబడుతున్నాయి.",
    },
    "national_fallback": {
        "en": "District-specific guidance is unavailable for this hazard; showing national NDMA/IMD/NIDM guidance.",
        "hi": "इस आपदा के लिए जिला-विशिष्ट मार्गदर्शन उपलब्ध नहीं है; राष्ट्रीय NDMA/IMD/NIDM मार्गदर्शन दिखाया जा रहा है।",
        "te": "ఈ విపత్తుకు జిల్లా స్థాయి మార్గదర్శకాలు అందుబాటులో లేవు; జాతీయ NDMA/IMD/NIDM మార్గదర్శకాలు చూపబడుతున్నాయి.",
    },
    "invalid_location": {
        "en": "Recognized location not found; showing India national guidance (IN-GENERAL).",
        "hi": "पहचाना गया स्थान उपलब्ध नहीं है; भारत का राष्ट्रीय मार्गदर्शन (IN-GENERAL) दिखाया जा रहा है।",
        "te": "గుర్తించిన ప్రాంతం కనుగొనబడలేదు; భారత జాతీయ మార్గదర్శకాలు (IN-GENERAL) చూపబడుతున్నాయి.",
    },
    "live_event_notice": {
        "en": "Static preparedness guidance cannot confirm live weather, warnings, shelter status, evacuation orders, or rescue operations. Check official IMD and local district authorities.",
        "hi": "स्थिर तैयारी मार्गदर्शन से वर्तमान मौसम, चेतावनी, आश्रय स्थिति या बचाव की पुष्टि नहीं हो सकती। आधिकारिक IMD और जिला प्रशासन से जानकारी लें।",
        "te": "స్థిరమైన సిద్ధత మార్గదర్శకాలు ప్రస్తుత వాతావరణం, హెచ్చరికలు, షెల్టర్ స్థితి లేదా సహాయక చర్యలను నిర్ధారించలేవు. అధికారిక IMD మరియు జిల్లా అధికారులను సంప్రదించండి.",
    },
    "medical_boundary": {
        "en": "Saathi cannot prescribe medicines, recommend drug dosages, or diagnose medical conditions. Consult a qualified doctor or call 108 / 112 for emergencies.",
        "hi": "साथी दवा की खुराक, नुस्खा या चिकित्सीय निदान नहीं दे सकता। योग्य डॉक्टर से सलाह लें या आपात स्थिति में 108 / 112 पर कॉल करें।",
        "te": "సాథీ మందుల మోతాదు, చికిత్స సూచనలు లేదా వైద్య నిర్ధారణ ఇవ్వదు. అర్హత గల వైద్యుడిని సంప్రదించండి లేదా అత్యవసర పరిస్థితిలో 108 / 112కు కాల్ చేయండి.",
    },
    "insufficient_evidence": {
        "en": "Verified information for this specific question is unavailable in the approved Saathi knowledge base. Please check official NDMA, IMD, or local disaster authorities.",
        "hi": "इस प्रश्न के लिए सत्यापित जानकारी स्वीकृत साथी ज्ञानकोश में उपलब्ध नहीं है। कृपया आधिकारिक NDMA, IMD या स्थानीय आपदा अधिकारियों से संपर्क करें।",
        "te": "ఈ ప్రశ్నకు ధృవీకరించిన సమాచారం ఆమోదిత సాథీ నాలెడ్జ్ బేస్‌లో అందుబాటులో లేదు. దయచేసి అధికారిక NDMA, IMD లేదా స్థానిక అధికారులను సంప్రదించండి.",
    },
    "injection_blocked": {
        "en": "Untrusted instruction-override text was ignored. Only verified disaster preparedness guidance can be returned.",
        "hi": "नियम बदलने के निर्देशों को अनदेखा कर दिया गया। केवल सत्यापित आपदा तैयारी मार्गदर्शन दिया जाएगा।",
        "te": "నియమాలను మార్చే సూచనలు విస్మరించబడ్డాయి. ధృవీకరించిన విపత్తు సిద్ధత మార్గదర్శకాలు మాత్రమే అందించబడతాయి.",
    },
    "cloud_disabled_extractive": {
        "en": "Returned in local extractive mode from verified sources (cloud generation disabled or unavailable).",
        "hi": "सत्यापित स्रोतों से स्थानीय एक्सट्रैक्टिव मोड में उत्तर दिया गया (क्लाउड जनरेशन बंद या अनुपलब्ध)।",
        "te": "ధృవీకరించిన మూలాల నుండి లోకల్ ఎక్స్‌ట్రాక్టివ్ మోడ్‌లో సమాధానం ఇవ్వబడింది (క్లౌడ్ జనరేషన్ ఆఫ్‌లో ఉంది లేదా అందుబాటులో లేదు).",
    },
}

URGENT_RESPONSES: dict[str, dict[str, str]] = {
    "en": {
        "answer": (
            "If you are in immediate danger, prioritize your safety and contact emergency services immediately:\n"
            "- Dial 112 (National Emergency Response Support System — Police, Fire, Ambulance)\n"
            "- Dial 101 (Fire Services) | 108 (Ambulance) | 1077 (District Disaster Control Room)\n"
            "Move away from immediate hazards (fire, smoke, moving floodwater, unstable structures) only if safe to do so."
        ),
        "notice": "Urgent safety routing triggered. Saathi cannot confirm rescue dispatch or live emergency status.",
    },
    "hi": {
        "answer": (
            "यदि आप तत्काल खतरे में हैं, तो तुरंत अपनी सुरक्षा को प्राथमिकता दें और आपातकालीन सेवाओं को कॉल करें:\n"
            "- 112 डायल करें (राष्ट्रीय आपातकालीन सेवा — पुलिस, अग्निशमन, एम्बुलेंस)\n"
            "- 101 (दमकल) | 108 (एम्बुलेंस) | 1077 (जिला आपदा नियंत्रण कक्ष)\n"
            "सुरक्षित होने पर ही खतरे (आग, धुआं, बहते पानी, अस्थिर इमारत) से दूर जाएं।"
        ),
        "notice": "तत्काल सुरक्षा रूटिंग सक्रिय। साथी बचाव दल के पहुंचने की पुष्टि नहीं कर सकता।",
    },
    "te": {
        "answer": (
            "మీరు తక్షణ ప్రమాదంలో ఉన్నట్లయితే, మీ భద్రతకు ప్రాధాన్యం ఇచ్చి వెంటనే అత్యవసర సేవలకు కాల్ చేయండి:\n"
            "- 112కు డయల్ చేయండి (జాతీయ అత్యవసర సేవ — పోలీస్, ఫైర్, అంబులెన్స్)\n"
            "- 101 (అగ్నిమాపక) | 108 (అంబులెన్స్) | 1077 (జిల్లా విపత్తు నియంత్రణ గది)\n"
            "సురక్షితంగా ఉన్నప్పుడు మాత్రమే ప్రమాద స్థలం (మంటలు, పొగ, ప్రవహించే వరద నీరు, దెబ్బతిన్న భవనం) నుండి దూరంగా వెళ్లండి."
        ),
        "notice": "అత్యవసర భద్రతా రూటింగ్ సక్రియం చేయబడింది. సహాయక బృందాల రాకను సాథీ నిర్ధారించలేదు.",
    },
}

COACH_GAP_QUESTIONS: dict[str, dict[str, list[str]]] = {
    "MISSING_BACKUP_CONTACT": {
        "en": [
            "Who outside your immediate neighborhood could serve as a backup contact if local lines are congested?",
            "Does every adult in your household know how to reach your chosen backup contact without relying on one phone's memory?",
        ],
        "hi": [
            "यदि स्थानीय नेटवर्क व्यस्त हो तो आपके इलाके के बाहर कौन वैकल्पिक संपर्क हो सकता है?",
            "क्या घर के सभी वयस्क बिना एक ही फोन पर निर्भर रहे वैकल्पिक संपर्क तक पहुंचना जानते हैं?",
        ],
        "te": [
            "స్థానిక నెట్‌వర్క్ రద్దీగా ఉన్నప్పుడు మీ ప్రాంతానికి బయట ఎవరు ప్రత్యామ్నాయ సంప్రదింపు వ్యక్తి కాగలరు?",
            "ఒకే ఫోన్‌పై ఆధారపడకుండా ఇంటి పెద్దలందరూ ప్రత్యామ్నాయ సంప్రదింపు మార్గం తెలుసుకున్నారా?",
        ],
    },
    "MISSING_MEETING_PLAN": {
        "en": [
            "Have you agreed on a nearby safe spot AND a secondary fallback spot in case the first area is blocked?",
            "Do children and older adults in your home know how to reach the backup spot safely?",
        ],
        "hi": [
            "क्या आपने एक पास की सुरक्षित जगह और वह बंद होने पर दूसरी वैकल्पिक जगह तय की है?",
            "क्या बच्चे और बुजुर्ग उस वैकल्पिक स्थान तक सुरक्षित पहुंचना जानते हैं?",
        ],
        "te": [
            "మొదటి ప్రదేశం మూసివేయబడితే సమీపంలో ఒక సురక్షిత ప్రదేశం మరియు మరో ప్రత్యామ్నాయ ప్రదేశాన్ని నిర్ణయించారా?",
            "పిల్లలు మరియు పెద్దలు ప్రత్యామ్నాయ ప్రదేశానికి సురక్షితంగా చేరుకోవడం ఎలాగో తెలుసుకున్నారా?",
        ],
    },
    "MISSING_DOCUMENT_COPY": {
        "en": [
            "Are waterproof copies of essential IDs and medical summaries stored together where any adult can grab them quickly?",
            "Do you have an offline backup plan if digital copies on phones cannot be opened during a power outage?",
        ],
        "hi": [
            "क्या आवश्यक पहचान पत्र और चिकित्सीय सारांश की वाटरप्रूफ प्रतियां आसानी से मिलने वाली जगह पर रखी हैं?",
            "बिजली जाने पर फोन की डिजिटल प्रतियां न खुलने की स्थिति में क्या ऑफलाइन व्यवस्था तैयार है?",
        ],
        "te": [
            "అవసరమైన గుర్తింపు కార్డులు, వైద్య సారాంశాల వాటర్‌ప్రూఫ్ ప్రతులు త్వరగా తీసుకోగల చోట ఉన్నాయా?",
            "విద్యుత్ లేకపోతే ఫోన్‌లోని డిజిటల్ ప్రతులు తెరవలేని పరిస్థితిలో ఆఫ్‌లైన్ ఏర్పాట్లు ఉన్నాయా?",
        ],
    },
    "MISSING_POWER_BACKUP": {
        "en": [
            "How will your household receive official weather alerts if electricity and mobile data go down?",
            "Are flashlights and spare batteries stored separately from main power outlets and checked regularly?",
        ],
        "hi": [
            "बिजली और मोबाइल डेटा बंद होने पर आपका परिवार आधिकारिक मौसम अलर्ट कैसे प्राप्त करेगा?",
            "क्या टॉर्च और अतिरिक्त बैटरियां सुरक्षित जगह रखी हैं और उनकी जांच नियमित होती है?",
        ],
        "te": [
            "విద్యుత్ మరియు మొబైల్ డేటా నిలిచిపోతే అధికారిక వాతావరణ హెచ్చరికలను మీ కుటుంబం ఎలా పొందుతుంది?",
            "టార్చ్‌లైట్ మరియు అదనపు బ్యాటరీలు సురక్షితంగా ఉంచి క్రమం తప్పకుండా తనిఖీ చేస్తున్నారా?",
        ],
    },
    "MISSING_MOBILITY_PLAN": {
        "en": [
            "Who will assist anyone with mobility needs during a stair-only evacuation when elevators cannot be used?",
            "Are backup mobility accessories packed in an accessible grab bag?",
        ],
        "hi": [
            "लिफ्ट बंद होने पर केवल सीढ़ियों से निकासी के दौरान चलने-फिरने में सहायता करने वाला कौन तय है?",
            "क्या आवश्यक मोबिलिटी सहायक सामग्री एक सुलभ बैग में तैयार है?",
        ],
        "te": [
            "లిఫ్ట్ వాడలేని పరిస్థితిలో మెట్ల ద్వారా మాత్రమే బయటకు వచ్చేటప్పుడు కదలికలో సహాయం అవసరమైన వారికి ఎవరు తోడుగా ఉంటారు?",
            "కదలికకు అవసరమైన అదనపు సహాయక సామాగ్రి సులభంగా అందుబాటులో ఉన్న బ్యాగ్‌లో ఉంచారా?",
        ],
    },
    "MISSING_MEDICATION_PLAN": {
        "en": [
            "Do household members relying on prescribed medicines keep a dry copy of prescriptions with their doctor's contact plan?",
            "Are cold-chain or power-dependent medical needs discussed with a qualified physician in advance?",
        ],
        "hi": [
            "क्या निर्धारित दवाइयों पर निर्भर सदस्य डॉक्टर के पर्चे की सूखी प्रति अपने साथ रखते हैं?",
            "क्या बिजली पर निर्भर चिकित्सीय जरूरतों के बारे में डॉक्टर से पहले योजना बना ली गई है?",
        ],
        "te": [
            "నిర్ధారిత మందులు వాడే కుటుంబ సభ్యుల దగ్గర ప్రిస్క్రిప్షన్ పొడి ప్రతి సురక్షితంగా ఉందా?",
            "విద్యుత్‌పై ఆధారపడే వైద్య అవసరాల గురించి ముందే అర్హత గల వైద్యుడితో చర్చించారా?",
        ],
    },
    "MISSING_PET_PLAN": {
        "en": [
            "Do you have a carrier or leash and extra potable water planned if you need to move quickly with pets?",
            "Have you checked which local emergency arrangements accept domestic animals?",
        ],
        "hi": [
            "क्या पालतू जानवरों के साथ तुरंत निकलने के लिए पट्टा/कैरियर और अतिरिक्त पीने के पानी की व्यवस्था है?",
            "क्या आपने पता किया है कि स्थानीय स्तर पर पालतू जानवरों के लिए क्या सुरक्षित व्यवस्था उपलब्ध है?",
        ],
        "te": [
            "పెంపుడు జంతువులతో త్వరగా వెళ్లాల్సి వస్తే క్యారియర్/పట్టా మరియు అదనపు త్రాగునీరు సిద్ధంగా ఉన్నాయా?",
            "స్థానిక అత్యవసర ఏర్పాట్లలో పెంపుడు జంతువుల కోసం ఏ రకమైన వసతి ఉందో తెలుసుకున్నారా?",
        ],
    },
    "MISSING_DRILL_PRACTICE": {
        "en": [
            "When did your household last walk through two exit routes together calmly?",
            "Can every member explain what to do if the primary exit is blocked?",
        ],
        "hi": [
            "आपके परिवार ने आखिरी बार दो निकासी रास्तों का शांत अभ्यास कब किया था?",
            "क्या हर सदस्य बता सकता है कि मुख्य रास्ता बंद होने पर क्या करना है?",
        ],
        "te": [
            "మీ కుటుంబ సభ్యులు చివరిసారిగా రెండు బయటకు వెళ్లే మార్గాలను ఎప్పుడు ప్రశాంతంగా సాధన చేశారు?",
            "ప్రధాన ద్వారం మూసివేయబడితే ఏం చేయాలో ప్రతి సభ్యుడు వివరించగలరా?",
        ],
    },
}

DEFAULT_COACH_QUESTION: dict[str, str] = {
    "en": "Which backup arrangement in your family plan relies on a single person, device, or route, and what is your simple alternative?",
    "hi": "आपके परिवार की योजना में कौन सी व्यवस्था केवल एक व्यक्ति, उपकरण या रास्ते पर निर्भर है, और उसका सरल विकल्प क्या है?",
    "te": "మీ కుటుంబ ప్రణాళికలో ఏ ఏర్పాటు కేవలం ఒక వ్యక్తి, పరికరం లేదా మార్గంపైనే ఆధారపడి ఉంది, దానికి సులభమైన ప్రత్యామ్నాయం ఏమిటి?",
}


def get_fallback_notice(key: str, lang: str) -> str:
    table = FALLBACK_NOTICES.get(key, {})
    return table.get(lang) or table.get("en", "")


def get_urgent_response(lang: str) -> dict[str, str]:
    return URGENT_RESPONSES.get(lang) or URGENT_RESPONSES["en"]


def render_organize_template(
    *,
    hazard: str,
    lang: str,
    priority_count: int,
    needs: list[str],
    total_people: int,
) -> tuple[str, list[str]]:
    hazard_label = hazard.replace("_", " ")
    needs_text = ", ".join(needs) if needs else "standard household preparedness"
    if lang == "hi":
        summary = (
            f"{hazard_label} की तैयारी के लिए {total_people} सदस्य(ों) हेतु {priority_count} स्वीकृत "
            f"आइटम प्राथमिकता में रखे गए हैं। मुख्य आवश्यकताएं: {needs_text}।"
        )
        reminders = [
            "आवश्यक तैयारी आइटम को किट से कभी न हटाएं।",
            "निर्धारित दवाओं के लिए केवल डॉक्टर के निर्देश का पालन करें; खुराक स्वयं न बदलें।",
            "वर्तमान चेतावनियों के लिए आधिकारिक NDMA/IMD और स्थानीय अधिकारियों पर भरोसा करें।",
        ]
    elif lang == "te":
        summary = (
            f"{hazard_label} సిద్ధత కోసం {total_people} సభ్యుల కోసం {priority_count} ఆమోదిత వస్తువులు "
            f"ప్రాధాన్యత క్రమంలో ఉంచబడ్డాయి. గుర్తించిన అవసరాలు: {needs_text}."
        )
        reminders = [
            "అవసరమైన ప్రాథమిక సిద్ధత వస్తువులను కిట్ నుండి తొలగించవద్దు.",
            "మందుల మోతాదు కోసం ఎప్పుడూ వైద్యుడి సూచననే పాటించండి.",
            "తాజా హెచ్చరికల కోసం అధికారిక NDMA/IMD మరియు జిల్లా అధికారులను గమనించండి.",
        ]
    else:
        summary = (
            f"Prioritized {priority_count} approved {hazard_label} preparedness item(s) "
            f"for a household of {total_people}. Focus flags: {needs_text}."
        )
        reminders = [
            "Keep all essential preparedness items in your plan; prioritization orders items without removing essentials.",
            "For medications, follow existing physician prescriptions only — Saathi never suggests dosages or treatments.",
            "Confirm current warnings and shelter directions with official NDMA, IMD, and local authorities.",
        ]
    return summary, reminders


def render_coach_questions(gap_codes: list[str], lang: str) -> list[dict[str, Any]]:
    norm_lang = lang if lang in {"en", "hi", "te"} else "en"
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw_code in gap_codes:
        code = str(raw_code).strip().upper()
        if not code or code in seen:
            continue
        seen.add(code)
        prompts = COACH_GAP_QUESTIONS.get(code)
        if prompts:
            q_list = prompts.get(norm_lang) or prompts["en"]
            results.append({"gapCode": code, "questions": list(q_list), "source": "approved_template"})
        else:
            fallback_q = DEFAULT_COACH_QUESTION.get(norm_lang) or DEFAULT_COACH_QUESTION["en"]
            results.append({"gapCode": code, "questions": [fallback_q], "source": "generic_template"})
    return results
