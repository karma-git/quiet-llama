import {
  Action,
  ActionPanel,
  Form,
  Icon,
  Keyboard,
  LaunchType,
  Toast,
  closeMainWindow,
  launchCommand,
  showHUD,
  showToast,
  useNavigation,
} from "@vicinae/api";
import { useCallback, useEffect, useState } from "react";
import {
  DEFAULT_MAX_WIDTH,
  DEFAULT_SECONDS,
  ensureBrainRunning,
  getFreefallStatus,
  launchTaskDetached,
  supportsLiveOutput,
  stopAgent,
  triggerVoiceToggle,
  validateTaskInput,
  type FreefallMode,
  type FreefallStatus,
  type TaskInput,
} from "../freefall";
import { LiveRunDetail } from "./LiveRunDetail";

export interface RunTaskInitialValues {
  task?: string;
  mode?: FreefallMode;
  privateTarget?: string;
  maxWidth?: string;
  seconds?: string;
}

interface RunTaskFormProps {
  initialValues?: RunTaskInitialValues;
  onRunCreated?: () => void;
  onOpenDashboard?: () => void;
}

function buildStatusSummary(status: FreefallStatus | null): string {
  if (!status) {
    return "Checking Freefall Brain and environment...";
  }
  const brainText = status.brainListening
    ? `Brain 127.0.0.1:${status.config.port}: Online`
    : `Brain 127.0.0.1:${status.config.port}: Offline (auto-starts on run)`;
  const agentText =
    status.activeAgents.length > 0
      ? `Agent: Active (PID ${status.activeAgents.map((p) => p.pid).join(", ")})`
      : "Agent: Idle";
  const providerText = `Provider: ${status.config.provider ?? "default"}`;
  const captureText = `Capture: ${status.config.waylandCapture}`;
  return `${brainText}  •  ${agentText}\n${providerText}  •  ${captureText}`;
}

export function RunTaskForm({ initialValues, onRunCreated, onOpenDashboard }: RunTaskFormProps) {
  const { push } = useNavigation();
  const [status, setStatus] = useState<FreefallStatus | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [task, setTask] = useState(initialValues?.task ?? "");
  const [mode, setMode] = useState<FreefallMode>(initialValues?.mode ?? "drive");
  const [privateTarget, setPrivateTarget] = useState(initialValues?.privateTarget ?? "");
  const [maxWidth, setMaxWidth] = useState(initialValues?.maxWidth ?? String(DEFAULT_MAX_WIDTH));
  const [seconds, setSeconds] = useState(initialValues?.seconds ?? String(DEFAULT_SECONDS));

  const [taskError, setTaskError] = useState<string | undefined>();
  const [privateError, setPrivateError] = useState<string | undefined>();
  const [secondsError, setSecondsError] = useState<string | undefined>();

  const refreshStatus = useCallback(async (silent = false) => {
    if (!silent) setIsLoading(true);
    try {
      const next = await getFreefallStatus();
      setStatus(next);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshStatus();
    const timer = setInterval(() => void refreshStatus(true), 5000);
    return () => clearInterval(timer);
  }, [refreshStatus]);

  const validateAndBuild = (rawValues?: Form.Values): TaskInput | null => {
    const candidate: TaskInput = {
      task: typeof rawValues?.task === "string" ? rawValues.task : task,
      mode: ((typeof rawValues?.mode === "string" ? rawValues.mode : mode) || "drive") as FreefallMode,
      privateTarget: typeof rawValues?.privateTarget === "string" ? rawValues.privateTarget : privateTarget,
      maxWidth: typeof rawValues?.maxWidth === "string" ? rawValues.maxWidth : maxWidth,
      seconds: typeof rawValues?.seconds === "string" ? rawValues.seconds : seconds,
    };

    setTaskError(undefined);
    setPrivateError(undefined);
    setSecondsError(undefined);

    const validated = validateTaskInput(candidate);
    if (!validated.ok) {
      if (validated.field === "task") {
        setTaskError(validated.message);
      } else if (validated.field === "privateTarget") {
        setPrivateError(validated.message);
      } else if (validated.field === "seconds") {
        setSecondsError(validated.message);
      }
      void showToast({
        style: Toast.Style.Failure,
        title: "Invalid task settings",
        message: validated.message,
      });
      return null;
    }

    return candidate;
  };

  const runDetached = async (rawValues?: Form.Values) => {
    const input = validateAndBuild(rawValues);
    if (!input) {
      return;
    }

    setIsSubmitting(true);
    const toast = await showToast({
      style: Toast.Style.Animated,
      title: status?.brainListening ? `Starting Freefall (${input.mode})...` : "Starting Freefall Brain...",
    });

    try {
      await ensureBrainRunning();
      toast.title = `Launching Freefall (${input.mode})...`;
      await closeMainWindow();
      await launchTaskDetached(input);
      onRunCreated?.();
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      toast.style = Toast.Style.Failure;
      toast.title = "Failed to launch Freefall";
      toast.message = message;
    } finally {
      setIsSubmitting(false);
    }
  };

  const runLiveInDetail = async (rawValues?: Form.Values) => {
    const input = validateAndBuild(rawValues);
    if (!input) {
      return;
    }
    push(<LiveRunDetail input={input} onFinished={onRunCreated} />);
  };

  const handleStopAgent = async () => {
    const res = await stopAgent();
    await showToast({
      style: res.ok ? Toast.Style.Success : Toast.Style.Failure,
      title: res.ok ? "Freefall agent stopped" : "Could not stop agent",
      message: res.output || undefined,
    });
    await refreshStatus();
  };

  const handleVoiceToggle = async () => {
    await closeMainWindow();
    const res = triggerVoiceToggle();
    if (!res.ok) {
      await showHUD(`Freefall Voice failed: ${res.error ?? "unknown error"}`);
    }
  };

  const handleOpenDashboard = async () => {
    if (onOpenDashboard) {
      onOpenDashboard();
      return;
    }
    try {
      await launchCommand({ name: "dashboard", type: LaunchType.UserInitiated });
    } catch (err) {
      await showToast({
        style: Toast.Style.Failure,
        title: "Could not open Control Center",
        message: err instanceof Error ? err.message : String(err),
      });
    }
  };

  const defaultToLiveView = mode === "dry-run";

  return (
    <Form
      isLoading={isLoading || isSubmitting}
      navigationTitle="Freefall: Run Task"
      actions={
        <ActionPanel>
          <ActionPanel.Section title="Run Task">
            {defaultToLiveView ? (
              <>
                <Action.SubmitForm
                  title="Run Dry-run & View Output"
                  icon={Icon.Eye}
                  onSubmit={(values) => void runLiveInDetail(values)}
                />
                <Action.SubmitForm
                  title="Run & Close Launcher (Detached)"
                  icon={Icon.Play}
                  shortcut={{ modifiers: ["cmd", "shift"], key: "return" }}
                  onSubmit={(values) => void runDetached(values)}
                />
              </>
            ) : (
              <>
                <Action.SubmitForm
                  title="Run & Close Launcher"
                  icon={Icon.Play}
                  onSubmit={(values) => void runDetached(values)}
                />
                {supportsLiveOutput(mode) && (
                  <Action.SubmitForm
                    title="Run & View Live Output"
                    icon={Icon.Terminal}
                    shortcut={{ modifiers: ["cmd", "shift"], key: "return" }}
                    onSubmit={(values) => void runLiveInDetail(values)}
                  />
                )}
              </>
            )}
          </ActionPanel.Section>

          <ActionPanel.Section title="Freefall Controls">
            <Action
              title="Open Control Center & Logs"
              icon={Icon.AppWindow}
              shortcut={{ modifiers: ["cmd"], key: "d" }}
              onAction={() => void handleOpenDashboard()}
            />
            <Action
              title="Stop Running Agent"
              icon={Icon.Stop}
              style={Action.Style.Destructive}
              shortcut={{ modifiers: ["cmd", "shift"], key: "s" }}
              onAction={() => void handleStopAgent()}
            />
            <Action
              title="Toggle Voice (freefall-talk)"
              icon={Icon.Microphone}
              shortcut={{ modifiers: ["cmd", "shift"], key: "v" }}
              onAction={() => void handleVoiceToggle()}
            />
            <Action
              title="Refresh Status"
              icon={Icon.ArrowClockwise}
              shortcut={Keyboard.Shortcut.Common.Refresh}
              onAction={() => void refreshStatus()}
            />
          </ActionPanel.Section>
        </ActionPanel>
      }
    >
      <Form.Description title="Freefall Status" text={buildStatusSummary(status)} />
      <Form.Separator />

      <Form.TextArea
        id="task"
        title="Task"
        placeholder="Describe what Freefall should do on your desktop..."
        autoFocus
        value={task}
        error={taskError}
        onChange={(value) => {
          setTask(value);
          if (taskError && value.trim()) {
            setTaskError(undefined);
          }
        }}
      />

      <Form.Dropdown
        id="mode"
        title="Mode"
        value={mode}
        onChange={(value) => {
          const nextMode = value as FreefallMode;
          setMode(nextMode);
          if (nextMode !== "background") {
            setPrivateError(undefined);
          }
        }}
      >
        <Form.Dropdown.Item
          value="drive"
          title="Drive — Real mouse & keyboard via Portal/libei"
          icon={Icon.Bolt}
        />
        <Form.Dropdown.Item
          value="dry-run"
          title="Dry-run — Plan actions on screen without clicking"
          icon={Icon.Eye}
        />
        <Form.Dropdown.Item
          value="background"
          title="Background — AT-SPI window control (pointer untouched)"
          icon={Icon.AppWindow}
        />
        <Form.Dropdown.Item
          value="guide"
          title="Guide — Point and explain without acting"
          icon={Icon.Compass}
        />
      </Form.Dropdown>

      <Form.TextField
        id="privateTarget"
        title="Target App / Window (--private)"
        placeholder={
          mode === "background"
            ? "Required: App name or pid:N (e.g. Firefox, pid:1234)"
            : "Optional: Restrict capture to one app/window (NAME or pid:N)"
        }
        info={
          mode === "background"
            ? "Required in Background mode so Freefall targets a single AT-SPI window without moving your pointer."
            : "Optional window name or pid:N passed to --private to restrict capture to one application."
        }
        value={privateTarget}
        error={privateError}
        onChange={(value) => {
          setPrivateTarget(value);
          if (privateError && value.trim()) {
            setPrivateError(undefined);
          }
        }}
      />

      <Form.Dropdown
        id="maxWidth"
        title="Max Screenshot Width"
        value={maxWidth}
        onChange={(value) => setMaxWidth(value)}
      >
        <Form.Dropdown.Item value="1280" title="1280 (Fast, default)" />
        <Form.Dropdown.Item value="1920" title="1920 (Full HD)" />
        <Form.Dropdown.Item value="960" title="960 (Compact)" />
      </Form.Dropdown>

      <Form.TextField
        id="seconds"
        title="Time Limit (seconds)"
        placeholder={String(DEFAULT_SECONDS)}
        info="Maximum run duration in seconds (10–3600). Default is 240."
        value={seconds}
        error={secondsError}
        onChange={(value) => {
          setSeconds(value);
          if (secondsError) {
            setSecondsError(undefined);
          }
        }}
      />
    </Form>
  );
}
