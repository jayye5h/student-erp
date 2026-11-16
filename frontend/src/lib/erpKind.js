// Which flavour of the ERP to show: a School ERP or an Institute ERP (college / university / coaching).
export const KINDS = {
  school: { label: "School ERP", noun: "School", staffTab: "School admin / staff", placeholder: "you@school.edu" },
  college: { label: "Institute ERP", noun: "College / University", staffTab: "Institute admin / faculty", placeholder: "you@university.edu" },
  coaching: { label: "Institute ERP", noun: "Coaching institute", staffTab: "Institute admin / faculty", placeholder: "you@institute.edu" },
};

export const PRESETS = {
  school: { staff: "admin@greenfield.demo", parent: "parent@greenfield.demo", student: "student@greenfield.demo" },
  college: { staff: "admin@chitkara.demo", parent: "parent@chitkara.demo", student: "student@chitkara.demo" },
  coaching: { staff: "admin@apex.demo", parent: "parent@apex.demo", student: "student@apex.demo" },
};
export const DEMO_PASSWORD = "Demo@1234";

export function kindFromType(type) {
  if (!type) return null;
  if (type === "School") return "school";
  if (type === "Coaching Institute" || type === "Vocational Institute") return "coaching";
  return "college";
}

export function getKind() {
  try {
    const k = localStorage.getItem("erp_kind");
    return KINDS[k] ? k : "school";
  } catch {
    return "school";
  }
}

export function setKind(k) {
  try {
    localStorage.setItem("erp_kind", k);
  } catch {
    /* storage unavailable */
  }
}

/** Kind for a signed-in user: the institution's real type wins over the login choice. */
export const userKind = (user) => kindFromType(user?.tenant?.type) || getKind();
export const erpLabel = (kind) => (KINDS[kind] || KINDS.school).label;
