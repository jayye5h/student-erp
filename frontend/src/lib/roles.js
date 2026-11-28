export const ROLES = [
  ["institution_admin", "Institution Admin"], ["campus_admin", "Campus Admin"], ["principal", "Principal / Director"],
  ["vice_principal", "Vice Principal / Coordinator"], ["admission_staff", "Admission Staff"], ["teacher", "Teacher / Faculty"],
  ["department_head", "Department Head"], ["accounts_staff", "Accounts / Finance"], ["health_officer", "Health Staff / Nurse"],
  ["sports_coordinator", "Sports / Activity Coordinator"], ["librarian", "Librarian"], ["transport_coordinator", "Transport Coordinator"],
  ["hostel_warden", "Hostel Warden"], ["hr_staff", "HR / Admin Staff"], ["counsellor", "Admission Counsellor"], ["external_auditor", "External Auditor"], ["admission_head", "Admission Head"], ["admission_coordinator", "Admission Coordinator"], ["kitchen_staff", "Kitchen Staff"],
  ["parent", "Parent / Guardian"], ["student", "Student"], ["alumni", "Alumni"],
];
export const ROLE_LABEL = Object.fromEntries(ROLES);
export const STAFF_ONLY = ["department_head", "accounts_staff", "sports_coordinator", "librarian", "transport_coordinator", "hostel_warden", "hr_staff", "counsellor", "external_auditor", "alumni", "admission_coordinator", "kitchen_staff"];
export const STUDENT_READERS = ["campus_admin", "vice_principal", "department_head", "accounts_staff", "sports_coordinator", "librarian", "transport_coordinator", "hostel_warden", "counsellor"];
