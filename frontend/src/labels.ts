export const SOURCE_LABEL: Record<string, string> = {
  private_kb: "Documents",
  web: "Web",
  database: "Database",
  direct: "Small talk",
  insufficient: "No answer found",
  blocked: "Blocked by guardrail",
  error: "Error",
};

export const GUARDRAIL_LABEL: Record<string, string> = {
  input_blocked: "Questions blocked",
  input_redacted: "Input redacted",
  output_redacted: "Output redacted",
  output_withheld: "Output withheld",
  ungrounded: "Ungrounded answers",
  login_failed: "Failed logins",
  document_uploaded: "Documents uploaded",
};
 