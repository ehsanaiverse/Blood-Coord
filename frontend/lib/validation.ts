// Shared auth validation — kept in sync with backend/app/core/validation.py

export const GMAIL_EMAIL_PATTERN = "[A-Za-z0-9._%+-]+@gmail\\.com";
export const EMAIL_ERROR_MESSAGE = "Only @gmail.com email addresses are supported.";
export const PASSWORD_ERROR_MESSAGE =
  "Password must be at least 8 characters with uppercase, lowercase, a number, and a symbol.";

export const PASSWORD_RULES = [
  { label: "8+ characters", test: (p: string) => p.length >= 8 },
  { label: "Upper & lowercase", test: (p: string) => /[a-z]/.test(p) && /[A-Z]/.test(p) },
  { label: "A number", test: (p: string) => /\d/.test(p) },
  { label: "A symbol", test: (p: string) => /[^A-Za-z0-9]/.test(p) },
];

export function isGmailEmail(email: string): boolean {
  return new RegExp(`^${GMAIL_EMAIL_PATTERN}$`).test(email.trim().toLowerCase());
}

export function isStrongPassword(password: string): boolean {
  return PASSWORD_RULES.every((rule) => rule.test(password));
}
