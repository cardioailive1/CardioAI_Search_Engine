import { q, one } from './db.js';
const m = (name, usd, popular) => ({ name, amount_cents: usd * 100, interval: 'month', ...(popular && { popular: true }) });
// Taken from the product sites and repositories. Edit them in the app under Products.
const PRODUCTS = [
  ['cardioai-pro-engine', 'CardioAI Pro Engine', 'One engine for hospital ECG, payer claims and wearable heart data', 'Brings hospital ECG and EHR records, payer claims and consumer wearable data through one central orchestrator, with quality checks, FHIR R4 and HL7 output, DICOM and PACS links, and model inference points.',
    ['Hospital, payer and wearable data in one pipeline', 'Data quality checks on every record', 'FHIR R4, HL7 and DICOM/PACS connections', 'Live activity log for every step'], 'cardioai pro, engine, orchestrator, ecg, ehr, fhir, hl7, dicom, pacs, interoperability, integration, claims, wearable, hospital', 'hospital IT and digital health teams, health systems, payers, digital health vendors',
    'https://www.cardioailivepro.com', []],
  ['ecg-mace-risk', 'ECG MACE Risk', 'ECG-based estimate of major adverse cardiac events, for clinician review', 'A research-stage model that reads a 12-lead ECG and returns a risk estimate for major adverse cardiac events. It is built and validated inside Mayo Clinic Platform and is meant to support a clinician, not replace one.',
    ['Reads standard 12-lead ECG', 'Built and validated in Mayo Clinic Platform Workspace', 'Output is a risk estimate for clinician review', 'Reviewer notes explain unusual results'], 'ecg, ekg, mace, major adverse cardiac events, risk, cardiology, cardiac risk, deep learning, mayo, 12-lead, heart attack, stroke', 'cardiology practices, health systems, cardiac research teams, clinical trial sponsors',
    'https://www.cardioailive.com', []],
  ['claims-risk', 'Claims Risk', 'Cardiovascular risk scoring from insurance claims', 'Scores cardiovascular risk from medical claims history, so payers and care-management teams can see which members may need outreach first.',
    ['Works from claims data', 'Member risk ranking for care teams', 'Built for payer and population health use', 'Reviewed with actuarial and clinical staff'], 'claims, payer, insurance, actuarial, risk score, population health, care management, members, underwriting, cardiovascular', 'health plans, payers, population health teams, care-management vendors',
    'https://www.cardioailive.com', []],
  ['agent-validation', 'Agent Validation', 'Test and check AI agents that touch health data before they go live', 'A validation service that runs checks on AI agents built on the Model Context Protocol, so a health system or vendor can see how an agent behaves before it handles real work.',
    ['Checks for MCP-based AI agents', 'Repeatable test runs and reports', 'Built for health data settings', 'Findings you can hand to a reviewer'], 'mcp, model context protocol, agent, validation, testing, ai agents, governance, safety, evaluation, compliance, assurance', 'health systems, digital health vendors, AI governance and compliance teams',
    'https://www.cardioailive.com', []],
  ['womens-cvd', "Women's CVD", "Heart risk tools built around women's cardiovascular health", "Cardiovascular risk tools designed around how heart disease shows up in women, including factors such as pregnancy history and menopause that general calculators often leave out.",
    ['Women-specific risk factors', 'Plain-language results', 'For clinicians and for the public', 'Supports conversations with a care team'], "women, womens health, cvd, cardiovascular, heart disease, pregnancy, menopause, preeclampsia, risk, gender, female", "women's health clinics, cardiology practices, health systems, employer wellness programs",
    'https://www.cardioailive.com', []],
  ['cvd-risk-calculator', 'CVD Risk Calculators', 'AI-assisted cardiovascular risk calculators', 'Calculators that estimate cardiovascular risk from routine health information and explain which factors matter most.',
    ['Risk from routine health information', 'Shows which factors matter most', 'Web based, nothing to install', 'For clinics and consumers'], 'cvd, cardiovascular, risk calculator, calculator, 10-year risk, cholesterol, blood pressure, diabetes, prevention, score, ascvd', 'primary care clinics, cardiology practices, wellness programs, health coaches',
    'https://www.cardioailive.com', []],
  ['iomt-monitoring', 'IoMT Monitoring', 'Live streaming of wearable and medical device heart data', 'A real-time backend that receives data from connected medical devices and wearables over WebSocket, so a dashboard can follow heart rate and other signals as they arrive.',
    ['Real-time WebSocket streaming', 'Connects wearables and medical devices', 'Feeds live dashboards and alerts', 'Built to plug into CardioAI Pro Engine'], 'iomt, internet of medical things, wearable, wearables, remote monitoring, rpm, heart rate, websocket, streaming, devices, telemetry, real-time', 'remote patient monitoring programs, device makers, digital health vendors, hospital at home teams',
    'https://www.cardioailive.com', []],
];
const AGENTS = [ // name, skill, every N minutes, config, instructions
  ['Scout', 'scout', 360, { max_per_run: 8 }, ''], ['Qualifier', 'qualify', 10, {}, ''],
  ['Outreach', 'outreach', 60, { followup_days: 4, max_followups: 2 }, ''], ['Closer', 'closer', 30, {}, ''],
  ['Collector', 'collect', 180, {}, ''], ['Ad Manager', 'ads', 1440, {}, ''], ['Indexer', 'index', 720, { refresh_hours: 24 }, ''],
  ['Content Writer', 'content', 10080, {}, 'An article that answers a question the ideal customer would search for.'],
];
export async function seed() {
  if (await one("SELECT 1 FROM settings WHERE key='seeded'")) return; // only ever once, so deletions stick
  for (const [i, [slug, name, tagline, description, features, keywords, ideal, url, plans]] of PRODUCTS.entries()) {
    const p = await one(`INSERT INTO products (slug,name,tagline,description,features,keywords,ideal_customer,url,plans,sort) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) ON CONFLICT (slug) DO NOTHING RETURNING id`,
      [slug, name, tagline, description, JSON.stringify(features), keywords, ideal, url, JSON.stringify(plans), i + 1]);
    if (p && url) await q('INSERT INTO sources (url,product_id) VALUES ($1,$2) ON CONFLICT DO NOTHING', [url, p.id]);
  }
  await q("INSERT INTO sources (url,max_pages) VALUES ('https://www.cardioailive.com',40) ON CONFLICT DO NOTHING");
  for (const [name, skill, mins, config, ins] of AGENTS) await q('INSERT INTO agents (name,skill,interval_minutes,config,instructions) VALUES ($1,$2,$3,$4,$5)', [name, skill, mins, JSON.stringify(config), ins]);
  await q("INSERT INTO settings VALUES ('seeded','true') ON CONFLICT DO NOTHING");
}
