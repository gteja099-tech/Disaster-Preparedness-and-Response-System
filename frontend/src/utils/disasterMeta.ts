import {
  Activity,
  CloudLightning,
  Flame,
  Mountain,
  Waves,
  Wind,
  type LucideIcon,
} from 'lucide-react';
import type { Hazard, Lang, LocationId } from '../types/api';

export interface DisasterMeta {
  hazard: Hazard;
  icon: LucideIcon;
  shortTitle: Record<Lang, string>;
  guideTitle: Record<Lang, string>;
  summary: Record<Lang, string>;
  tintBg: string;
  tintInk: string;
  tintBorder: string;
}

export const DISASTER_LIST: DisasterMeta[] = [
  {
    hazard: 'flood',
    icon: Waves,
    shortTitle: { en: 'Flood', hi: 'बाढ़', te: 'వరద' },
    guideTitle: {
      en: 'Flood safety guide',
      hi: 'बाढ़ सुरक्षा मार्गदर्शिका',
      te: 'వరద భద్రతా మార్గదర్శి',
    },
    summary: {
      en: 'Heavy rain, waterlogging, and safe relocation steps.',
      hi: 'भारी बारिश, जलभराव और सुरक्षित स्थान पर जाने के कदम।',
      te: 'భారీ వర్షాలు, నీటి నిల్వ మరియు సురక్షిత తరలింపు చర్యలు.',
    },
    tintBg: '#E6F2ED',
    tintInk: '#0E4F4A',
    tintBorder: '#C1DCD2',
  },
  {
    hazard: 'cyclone',
    icon: Wind,
    shortTitle: { en: 'Cyclone', hi: 'चक्रवात', te: 'తుఫాను' },
    guideTitle: {
      en: 'Cyclone safety guide',
      hi: 'चक्रवात सुरक्षा मार्गदर्शिका',
      te: 'తుఫాను భద్రతా మార్గదర్శి',
    },
    summary: {
      en: 'High winds, home prep, shelter timing, and calm recovery.',
      hi: 'तेज़ हवाएँ, घर की तैयारी, आश्रय और सुरक्षित वापसी।',
      te: 'బలమైన గాలులు, ఇంటి భద్రత, ఆశ్రయం మరియు తిరిగి రావడం.',
    },
    tintBg: '#E8F0F2',
    tintInk: '#0E4F4A',
    tintBorder: '#C4D6DC',
  },
  {
    hazard: 'earthquake',
    icon: Activity,
    shortTitle: { en: 'Earthquake', hi: 'भूकंप', te: 'భూకంపం' },
    guideTitle: {
      en: 'Earthquake safety guide',
      hi: 'भूकंप सुरक्षा मार्गदर्शिका',
      te: 'భూకంప భద్రతా మార్గదర్శి',
    },
    summary: {
      en: 'Drop, cover, hold on, and aftershock checks.',
      hi: 'झुकें, ढकें, पकड़ें और झटकों के बाद जाँच।',
      te: 'వంగి, తలను రక్షించుకొని, గట్టిగా పట్టుకోండి.',
    },
    tintBg: '#F4EFE6',
    tintInk: '#5E4B27',
    tintBorder: '#DECFAF',
  },
  {
    hazard: 'fire',
    icon: Flame,
    shortTitle: { en: 'Fire', hi: 'आग', te: 'అగ్ని ప్రమాదం' },
    guideTitle: {
      en: 'Fire safety guide',
      hi: 'अग्नि सुरक्षा मार्गदर्शिका',
      te: 'అగ్ని భద్రతా మార్గదర్శి',
    },
    summary: {
      en: 'Smoke safety, clear exits, stairs only, and burn care.',
      hi: 'धुएँ से बचाव, निकास मार्ग, केवल सीढ़ियाँ और देखभाल।',
      te: 'పొగ నుండి రక్షణ, బయటకు వెళ్లే మార్గాలు మరియు జాగ్రత్తలు.',
    },
    tintBg: '#FDF2EF',
    tintInk: '#9B2C1B',
    tintBorder: '#EBCAC3',
  },
  {
    hazard: 'landslide',
    icon: Mountain,
    shortTitle: { en: 'Landslide', hi: 'भूस्खलन', te: 'కొండచరియలు' },
    guideTitle: {
      en: 'Landslide safety guide',
      hi: 'भूस्खलन सुरक्षा मार्गदर्शिका',
      te: 'కొండచరియల భద్రతా మార్గదర్శి',
    },
    summary: {
      en: 'Slope warning signs, monsoon caution, and safe routes.',
      hi: 'ढलान के चेतावनी संकेत और मानसून के सुरक्षित मार्ग।',
      te: 'కొండ వాలు హెచ్చరిక సంకేతాలు మరియు సురక్షిత మార్గాలు.',
    },
    tintBg: '#ECEEE9',
    tintInk: '#2F483E',
    tintBorder: '#CCD3C7',
  },
  {
    hazard: 'severe_storm',
    icon: CloudLightning,
    shortTitle: { en: 'Severe storm', hi: 'तेज़ तूफ़ान', te: 'భారీ తుఫాను' },
    guideTitle: {
      en: 'Severe storm safety guide',
      hi: 'तेज़ तूफ़ान सुरक्षा मार्गदर्शिका',
      te: 'భారీ తుఫాను భద్రతా మార్గదర్శి',
    },
    summary: {
      en: 'Lightning safety, indoor shelter, and power outages.',
      hi: 'बिजली से बचाव, घर के अंदर सुरक्षा और बिजली कटौती।',
      te: 'పిడుగుల నుండి రక్షణ, ఇంటా రక్షణ మరియు విద్యుత్ అంతరాయం.',
    },
    tintBg: '#EEF1F4',
    tintInk: '#2E4354',
    tintBorder: '#CBD4DD',
  },
];

export const DISASTER_BY_HAZARD: Record<Hazard, DisasterMeta> = DISASTER_LIST.reduce(
  (acc, item) => {
    acc[item.hazard] = item;
    return acc;
  },
  {} as Record<Hazard, DisasterMeta>
);

export interface LocationMeta {
  id: LocationId;
  name: Record<Lang, string>;
  region: Record<Lang, string>;
  desc: Record<Lang, string>;
}

export const LOCATION_LIST: LocationMeta[] = [
  {
    id: 'IN-AP-VSKP',
    name: {
      en: 'Visakhapatnam',
      hi: 'विशाखापट्टनम',
      te: 'విశాఖపట్నం',
    },
    region: {
      en: 'Andhra Pradesh',
      hi: 'आंध्र प्रदेश',
      te: 'ఆంధ్ర ప్రదేశ్',
    },
    desc: {
      en: 'Coastal district guidance with APSDMA & GVMC emergency numbers.',
      hi: 'APSDMA और GVMC आपातकालीन नंबरों के साथ तटीय जिला मार्गदर्शन।',
      te: 'APSDMA మరియు GVMC అత్యవసర నంబర్లతో తీర ప్రాంత మార్గదర్శి.',
    },
  },
  {
    id: 'IN-TS-HYD',
    name: {
      en: 'Hyderabad',
      hi: 'हैदराबाद',
      te: 'హైదరాబాద్',
    },
    region: {
      en: 'Telangana',
      hi: 'तेलंगाना',
      te: 'తెలంగాణ',
    },
    desc: {
      en: 'Urban flood and fire safety guidance with Telangana state contacts.',
      hi: 'तेलंगाना संपर्क नंबरों के साथ शहरी बाढ़ और अग्नि सुरक्षा मार्गदर्शन।',
      te: 'తెలంగాణ సంప్రదింపులతో పట్టణ వరద మరియు అగ్ని భద్రత.',
    },
  },
  {
    id: 'IN-GENERAL',
    name: {
      en: 'Anywhere in India',
      hi: 'भारत (सामान्य)',
      te: 'భారతదేశం (సాధారణం)',
    },
    region: {
      en: 'National guidance',
      hi: 'राष्ट्रीय मार्गदर्शन',
      te: 'జాతీయ మార్గదర్శి',
    },
    desc: {
      en: 'National NDMA & IMD safety guidance and pan-India 112/1078 helplines.',
      hi: 'राष्ट्रीय NDMA और IMD मार्गदर्शन तथा अखिल भारतीय 112/1078 हेल्पलाइन।',
      te: 'జాతీయ NDMA & IMD మార్గదర్శి మరియు 112/1078 హెల్ప్‌లైన్‌లు.',
    },
  },
];

export const EMERGENCY_NUMBERS = [
  { number: '112', label: 'All emergencies', desc: 'Police, fire, ambulance' },
  { number: '1077', label: 'District control room', desc: 'Local disaster support' },
  { number: '108', label: 'Ambulance', desc: 'Medical emergency' },
  { number: '101', label: 'Fire service', desc: 'Fire & rescue' },
];
