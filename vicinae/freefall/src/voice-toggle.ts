import { Toast, closeMainWindow, showHUD, showToast } from "@vicinae/api";
import { triggerVoiceToggle } from "./freefall";

export default async function VoiceToggleCommand() {
  await closeMainWindow();
  const res = triggerVoiceToggle();
  if (!res.ok) {
    await showToast({
      style: Toast.Style.Failure,
      title: "Freefall Voice failed",
      message: res.error ?? "Unable to start freefall-talk",
    });
    return;
  }
  await showHUD("Freefall: Voice toggled");
}
