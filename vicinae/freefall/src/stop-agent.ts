import { Toast, showHUD, showToast } from "@vicinae/api";
import { stopAgent } from "./freefall";

export default async function StopAgentCommand() {
  const res = await stopAgent();
  const detail = res.output.split(/\r?\n/).find((line) => line.trim().length > 0) ?? "";
  if (res.ok) {
    await showHUD(detail ? `Freefall: ${detail}` : "Freefall agent stopped");
  } else {
    await showToast({
      style: Toast.Style.Failure,
      title: "Freefall stop failed",
      message: detail || `Exited with code ${res.exitCode ?? 1}`,
    });
  }
}
