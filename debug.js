const output = document.getElementById("debug-log");
const feedback = document.getElementById("debug-feedback");
const lines = [];
const previous = new Map();

export function debug(area, message, {changeOnly = false} = {}) {
  if (changeOnly && previous.get(area) === message) return;
  if (changeOnly) previous.set(area, message);
  const password = document.getElementById("obs-password").value;
  const safe = message.replace(/\b(?:wss?|https?):\/\/[^\s]+/gi, "[address]");
  const line = password ? safe.replaceAll(password, "[redacted]") : safe;
  lines.push(`${new Date().toISOString()} [${area}] ${line.replace(/\s+/g, " ").slice(0, 400)}`);
  if (lines.length > 150) lines.shift();
  output.textContent = lines.join("\n");
}

export function resetDebugState() {
  previous.clear();
}

document.getElementById("copy-debug").onclick = async () => {
  try {
    await navigator.clipboard.writeText(output.textContent);
    feedback.textContent = "Copied.";
  } catch {
    feedback.textContent = "Select the log text and copy it manually.";
  }
};

document.getElementById("clear-debug").onclick = () => {
  lines.length = 0;
  resetDebugState();
  output.textContent = "";
  feedback.textContent = "Cleared.";
};
