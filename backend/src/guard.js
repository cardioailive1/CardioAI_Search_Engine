// Healthcare marketing guardrails. Agents write the copy, but this file decides what may leave the building.
const RULES = [
  [/\bFDA[\s-]*(cleared|approved|authori[sz]ed|registered|certified)\b/i, 'claims FDA clearance or approval'],
  [/\b(CE[\s-]*marked|HIPAA[\s-]*(certified|compliant guaranteed))\b/i, 'claims a certification we have not confirmed'],
  [/\b(guarantee[sd]?|100\s?%|risk[\s-]*free|cure[sd]?|miracle)\b/i, 'makes a guarantee'],
  [/\b(diagnos(e|es|ed|ing|is)|detects? (heart|cardiac)|prevents? (heart|cardiac|death)|predicts? (death|mortality))\b/i, 'implies diagnosis or prevention'],
  [/\b(sensitivity|specificity|accuracy|accurate|AUC|AUROC|precision)\b[^.]{0,40}\d|\d+(\.\d+)?\s?%\s*(accura|sensitiv|specific)/i, 'quotes an accuracy figure'],
  [/\b(clinically proven|proven to|replaces? (your |the )?(doctor|cardiologist|clinician))\b/i, 'overstates clinical evidence'],
];
/** Returns a short reason when marketing text makes a claim we may not make, otherwise null. */
export const claimsIssue = (text) => { for (const [re, why] of RULES) if (re.test(String(text || ''))) return why; return null; };

const PHI = [
  [/\b\d{3}-\d{2}-\d{4}\b/, 'a Social Security number'],
  [/\b(mrn|medical record( number| no\.?)?)\b\s*[:#]?\s*\w{4,}/i, 'a medical record number'],
  [/\b(dob|date of birth|born on)\b\s*[:\-]?\s*\d/i, 'a date of birth'],
  [/\b(patient|pt)\s*(id|number|no\.?)\s*[:#]?\s*\w{4,}/i, 'a patient ID'],
];
/** The public form is for business enquiries. Patient details must never be typed into it. */
export const phiIssue = (text) => { for (const [re, why] of PHI) if (re.test(String(text || ''))) return why; return null; };
