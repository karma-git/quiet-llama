import {
  Action,
  ActionPanel,
  Alert,
  Color,
  Icon,
  Keyboard,
  List,
  Toast,
  closeMainWindow,
  confirmAlert,
  showHUD,
  showToast,
  useNavigation,
} from "@vicinae/api";
import { useCallback, useEffect, useState } from "react";
import {
  clearRunHistory,
  ensureBrainRunning,
  formatBytes,
  formatCodeBlock,
  formatRelativeTime,
  getFreefallStatus,
  launchTaskDetached,
  supportsLiveOutput,
  listJsonlRunFiles,
  loadRunHistory,
  readLogTail,
  readRunLog,
  restartBrain,
  stopAgent,
  stopBrain,
  triggerVoiceToggle,
  type FreefallStatus,
  type JsonlRunFile,
  type LogTailResult,
  type RunRecord,
} from "../freefall";
import { DoctorDetail } from "./DoctorDetail";
import { JsonlReplayDetail } from "./JsonlReplayDetail";
import { LiveRunDetail } from "./LiveRunDetail";
import { RunTaskForm } from "./RunTaskForm";

interface DashboardState {
  status: FreefallStatus;
  runs: RunRecord[];
  brainLog: LogTailResult;
  talkLog: LogTailResult;
  jsonlRuns: JsonlRunFile[];
}

function runStatusPresentation(status: RunRecord["status"]): {
  label: string;
  color: Color;
  icon: Icon;
} {
  switch (status) {
    case "running":
      return { label: "Running", color: Color.Blue, icon: Icon.CircleProgress };
    case "succeeded":
      return { label: "Done", color: Color.Green, icon: Icon.CheckCircle };
    case "stopped":
      return { label: "Stopped", color: Color.Yellow, icon: Icon.Stop };
    case "failed":
      return { label: "Failed", color: Color.Red, icon: Icon.XMarkCircle };
  }
}

export function DashboardView() {
  const { push, pop } = useNavigation();
  const [selectedId, setSelectedId] = useState("");
  const [data, setData] = useState<DashboardState | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refresh = useCallback(async (silent = false) => {
    if (!silent) setIsLoading(true);
    try {
      const status = await getFreefallStatus();
      const runs = loadRunHistory();
      const brainLog = readLogTail(status.config.brainLogPath, 120);
      const talkLog = readLogTail(status.config.talkLogPath, 120);
      const jsonlRuns = listJsonlRunFiles();
      setData({ status, runs, brainLog, talkLog, jsonlRuns });
    } catch (err) {
      await showToast({
        style: Toast.Style.Failure,
        title: "Failed to load Freefall status",
        message: err instanceof Error ? err.message : String(err),
      });
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = setInterval(() => void refresh(true), 5000);
    return () => clearInterval(timer);
  }, [refresh]);

  const handleStartBrain = async () => {
    const toast = await showToast({
      style: Toast.Style.Animated,
      title: "Starting Freefall Brain...",
    });
    try {
      const res = await ensureBrainRunning();
      toast.style = Toast.Style.Success;
      toast.title = res.alreadyRunning
        ? `Brain already online on :${res.port}`
        : `Brain started on :${res.port}`;
    } catch (err) {
      toast.style = Toast.Style.Failure;
      toast.title = "Failed to start Brain";
      toast.message = err instanceof Error ? err.message : String(err);
    } finally {
      await refresh();
    }
  };

  const handleRestartBrain = async () => {
    const toast = await showToast({
      style: Toast.Style.Animated,
      title: "Restarting Freefall Brain...",
    });
    try {
      const res = await restartBrain();
      toast.style = Toast.Style.Success;
      toast.title = `Brain restarted on :${res.port}`;
    } catch (err) {
      toast.style = Toast.Style.Failure;
      toast.title = "Failed to restart Brain";
      toast.message = err instanceof Error ? err.message : String(err);
    } finally {
      await refresh();
    }
  };

  const handleStopBrain = async () => {
    const toast = await showToast({
      style: Toast.Style.Animated,
      title: "Stopping Freefall Brain...",
    });
    try {
      const res = await stopBrain();
      if (res.stillListening) {
        toast.style = Toast.Style.Failure;
        toast.title = "Brain port is still listening";
      } else {
        toast.style = Toast.Style.Success;
        toast.title =
          res.stoppedPids.length > 0
            ? `Stopped Brain (PID ${res.stoppedPids.join(", ")})`
            : "Brain is offline";
      }
    } catch (err) {
      toast.style = Toast.Style.Failure;
      toast.title = "Failed to stop Brain";
      toast.message = err instanceof Error ? err.message : String(err);
    } finally {
      await refresh();
    }
  };

  const handleStopAgent = async () => {
    const toast = await showToast({
      style: Toast.Style.Animated,
      title: "Stopping Freefall agent...",
    });
    const res = await stopAgent();
    toast.style = res.ok ? Toast.Style.Success : Toast.Style.Failure;
    toast.title = res.ok ? "Stop command sent" : "Failed to stop agent";
    toast.message = res.output || undefined;
    await refresh();
  };

  const handleVoiceToggle = async () => {
    await closeMainWindow();
    const res = triggerVoiceToggle();
    if (!res.ok) {
      await showHUD(`Freefall Voice failed: ${res.error ?? "unknown error"}`);
    }
  };

  const handleRerunTask = async (run: RunRecord, forceLive = false) => {
    const input = {
      task: run.task,
      mode: run.mode,
      privateTarget: run.privateTarget,
      maxWidth: String(run.maxWidth),
      seconds: String(run.seconds),
    };

    if (supportsLiveOutput(run.mode) && (forceLive || run.mode === "dry-run")) {
      push(<LiveRunDetail input={input} onFinished={() => void refresh()} />);
      return;
    }

    const toast = await showToast({
      style: Toast.Style.Animated,
      title: `Re-running (${run.mode})...`,
    });
    try {
      await ensureBrainRunning();
      await closeMainWindow();
      await launchTaskDetached(input);
    } catch (err) {
      toast.style = Toast.Style.Failure;
      toast.title = "Failed to re-run task";
      toast.message = err instanceof Error ? err.message : String(err);
    }
  };

  const handleClearHistory = async () => {
    const confirmed = await confirmAlert({
      title: "Clear Freefall Run History?",
      message: "Removes saved entries from ~/.freefall/vicinae-runs.json. Log files in /tmp are not deleted.",
      primaryAction: {
        title: "Clear History",
        style: Alert.ActionStyle.Destructive,
      },
    });
    if (!confirmed) {
      return;
    }
    clearRunHistory();
    await showToast({
      style: Toast.Style.Success,
      title: "Run history cleared",
    });
    await refresh();
  };

  const status = data?.status;
  const config = status?.config;
  const brainOnline = Boolean(status?.brainListening);
  const activeAgentCount = status?.activeAgents.length ?? 0;
  const activeTalkCount = status?.activeTalkProcesses.length ?? 0;
  const anyActive = activeAgentCount > 0 || activeTalkCount > 0;

  return (
    <List
      isLoading={isLoading}
      isShowingDetail
      onSelectionChange={setSelectedId}
      navigationTitle="Freefall: Control Center"
      searchBarPlaceholder="Filter controls, runs, and logs..."
    >
      <List.Section title="Status & Quick Actions">
        <List.Item
          id="brain-server"
          title={`Brain Server (127.0.0.1:${config?.port ?? 18765})`}
          subtitle={config?.provider ?? "default provider"}
          keywords={["brain", "server", "status", "start", "restart", "stop", "port"]}
          icon={{
            source: Icon.ComputerChip,
            tintColor: brainOnline ? Color.Green : Color.SecondaryText,
          }}
          accessories={[
            {
              tag: {
                value: brainOnline ? "Online" : "Offline",
                color: brainOnline ? Color.Green : Color.Red,
              },
            },
          ]}
          detail={
            <List.Item.Detail
              markdown={`## Brain Log Tail\n\n${formatCodeBlock(
                data?.brainLog.content ?? "",
                `No brain log at ${config?.brainLogPath ?? "/tmp/freefall-drive-brain-18765.log"}`,
              )}`}
              metadata={
                <List.Item.Detail.Metadata>
                  <List.Item.Detail.Metadata.TagList title="State">
                    <List.Item.Detail.Metadata.TagList.Item
                      text={brainOnline ? "Online" : "Offline"}
                      color={brainOnline ? Color.Green : Color.Red}
                    />
                  </List.Item.Detail.Metadata.TagList>
                  <List.Item.Detail.Metadata.Label
                    title="Endpoint"
                    text={config?.brainUrl ?? "ws://127.0.0.1:18765/v1/session"}
                  />
                  <List.Item.Detail.Metadata.Label
                    title="PID"
                    text={
                      status && status.brainProcesses.length > 0
                        ? status.brainProcesses.map((p) => String(p.pid)).join(", ")
                        : "—"
                    }
                  />
                  <List.Item.Detail.Metadata.Separator />
                  <List.Item.Detail.Metadata.Label
                    title="Provider"
                    text={config?.provider ?? "(default)"}
                  />
                  <List.Item.Detail.Metadata.Label
                    title="Decider"
                    text={config?.decider ?? "(default)"}
                  />
                  <List.Item.Detail.Metadata.Label title="STT" text={config?.stt ?? "(default)"} />
                  <List.Item.Detail.Metadata.Label
                    title="Wayland Capture"
                    text={config?.waylandCapture ?? "portal"}
                  />
                  <List.Item.Detail.Metadata.Label
                    title="Env File"
                    text={config?.envFileExists ? config.envFilePath : "Not found"}
                  />
                </List.Item.Detail.Metadata>
              }
            />
          }
          actions={
            <ActionPanel>
              {brainOnline ? (
                <>
                  <Action
                    title="Restart Brain"
                    icon={Icon.ArrowClockwise}
                    onAction={() => void handleRestartBrain()}
                  />
                  <Action
                    title="Stop Brain"
                    icon={Icon.Power}
                    style={Action.Style.Destructive}
                    shortcut={{ modifiers: ["cmd", "shift"], key: "x" }}
                    onAction={() => void handleStopBrain()}
                  />
                </>
              ) : (
                <Action
                  title="Start Brain"
                  icon={Icon.Play}
                  onAction={() => void handleStartBrain()}
                />
              )}
              <Action
                title="Refresh"
                icon={Icon.RotateClockwise}
                shortcut={Keyboard.Shortcut.Common.Refresh}
                onAction={() => void refresh()}
              />
              {data?.brainLog.content ? (
                <Action.CopyToClipboard
                  title="Copy Brain Log"
                  content={data.brainLog.content}
                  shortcut={Keyboard.Shortcut.Common.Copy}
                />
              ) : null}
            </ActionPanel>
          }
        />

        <List.Item
          id="active-agent"
          title="Active Agent / Emergency Stop"
          subtitle={
            anyActive
              ? `${activeAgentCount} client(s), ${activeTalkCount} voice`
              : "No active client"
          }
          keywords={["stop", "kill", "abort", "emergency", "agent", "active", "running"]}
          icon={{
            source: anyActive ? Icon.Stop : Icon.CheckCircle,
            tintColor: anyActive ? Color.Red : Color.Green,
          }}
          accessories={[
            {
              tag: {
                value: anyActive ? "Active" : "Idle",
                color: anyActive ? Color.Orange : Color.SecondaryText,
              },
            },
          ]}
          detail={
            <List.Item.Detail
              markdown={[
                "## Active Processes",
                status && status.activeAgents.length > 0
                  ? status.activeAgents
                      .map((p) => `- **freefall-linux** (PID \`${p.pid}\`): \`${p.command}\``)
                      .join("\n")
                  : "_No active `freefall-linux` process detected._",
                status && status.activeTalkProcesses.length > 0
                  ? status.activeTalkProcesses
                      .map((p) => `- **freefall-talk** (PID \`${p.pid}\`): \`${p.command}\``)
                      .join("\n")
                  : "_No active `freefall-talk` process detected._",
              ].join("\n\n")}
              metadata={
                <List.Item.Detail.Metadata>
                  <List.Item.Detail.Metadata.Label
                    title="freefall"
                    text={status?.binaries.freefall ?? "Missing"}
                  />
                  <List.Item.Detail.Metadata.Label
                    title="freefall-linux"
                    text={status?.binaries.freefallLinux ?? "Missing"}
                  />
                  <List.Item.Detail.Metadata.Label
                    title="freefall-drive"
                    text={status?.binaries.freefallDrive ?? "Missing"}
                  />
                  <List.Item.Detail.Metadata.Label
                    title="freefall-talk"
                    text={status?.binaries.freefallTalk ?? "Missing"}
                  />
                </List.Item.Detail.Metadata>
              }
            />
          }
          actions={
            <ActionPanel>
              <Action
                title="Stop Agent (freefall-linux stop)"
                icon={Icon.Stop}
                style={Action.Style.Destructive}
                onAction={() => void handleStopAgent()}
              />
              <Action
                title="Refresh"
                icon={Icon.ArrowClockwise}
                shortcut={Keyboard.Shortcut.Common.Refresh}
                onAction={() => void refresh()}
              />
              <Action.Push
                title="New Task..."
                icon={Icon.Plus}
                shortcut={Keyboard.Shortcut.Common.New}
                target={
                  <RunTaskForm
                    onRunCreated={() => void refresh()}
                    onOpenDashboard={() => pop()}
                  />
                }
              />
            </ActionPanel>
          }
        />

        <List.Item
          id="new-task"
          title="New Task..."
          subtitle="Open Run Task form"
          keywords={["run", "task", "new", "drive", "dry-run", "background", "guide"]}
          icon={{ source: Icon.Plus, tintColor: Color.Blue }}
          detail={
            <List.Item.Detail
              markdown={[
                "## Run a Freefall Task",
                "Launch the interactive form to dispatch a task in any mode:",
                "- **Drive** — Real mouse & keyboard control via Portal/libei (closes Vicinae before capturing).",
                "- **Dry-run** — Plan actions on your real screen without clicking; inspect live output in Vicinae.",
                "- **Background** — AT-SPI background control for a specific `--private` app/window without moving your pointer.",
                "- **Guide** — Point and explain without taking action.",
              ].join("\n\n")}
            />
          }
          actions={
            <ActionPanel>
              <Action.Push
                title="Open Run Task Form"
                icon={Icon.Play}
                target={
                  <RunTaskForm
                    onRunCreated={() => void refresh()}
                    onOpenDashboard={() => pop()}
                  />
                }
              />
              <Action
                title="Refresh"
                icon={Icon.ArrowClockwise}
                shortcut={Keyboard.Shortcut.Common.Refresh}
                onAction={() => void refresh()}
              />
            </ActionPanel>
          }
        />

        <List.Item
          id="voice-toggle"
          title="Voice Command (freefall-talk --toggle)"
          subtitle={activeTalkCount > 0 ? "Recording active" : config?.stt ?? "whisper:turbo"}
          keywords={["voice", "talk", "mic", "stt", "speak", "record"]}
          icon={{
            source: Icon.Microphone,
            tintColor: activeTalkCount > 0 ? Color.Red : Color.Purple,
          }}
          accessories={
            activeTalkCount > 0
              ? [{ tag: { value: "Listening", color: Color.Red } }]
              : [{ text: "Toggle" }]
          }
          detail={
            <List.Item.Detail
              markdown={`## Voice Talk Log\n\n${formatCodeBlock(
                data?.talkLog.content ?? "",
                `No voice log yet at ${config?.talkLogPath ?? "/tmp/freefall-talk.log"}`,
              )}`}
              metadata={
                <List.Item.Detail.Metadata>
                  <List.Item.Detail.Metadata.Label
                    title="STT Model"
                    text={config?.stt ?? "whisper:turbo (default)"}
                  />
                  <List.Item.Detail.Metadata.Label
                    title="Log File"
                    text={config?.talkLogPath ?? "/tmp/freefall-talk.log"}
                  />
                </List.Item.Detail.Metadata>
              }
            />
          }
          actions={
            <ActionPanel>
              <Action
                title="Toggle Voice Recording"
                icon={Icon.Microphone}
                onAction={() => void handleVoiceToggle()}
              />
              <Action
                title="Refresh"
                icon={Icon.ArrowClockwise}
                shortcut={Keyboard.Shortcut.Common.Refresh}
                onAction={() => void refresh()}
              />
              {data?.talkLog.content ? (
                <Action.CopyToClipboard
                  title="Copy Voice Log"
                  content={data.talkLog.content}
                  shortcut={Keyboard.Shortcut.Common.Copy}
                />
              ) : null}
            </ActionPanel>
          }
        />

        <List.Item
          id="doctor"
          title="System Diagnostics (freefall doctor)"
          subtitle="Check Wayland, PipeWire, evdev, mic & providers"
          keywords={["doctor", "diagnostics", "health", "check", "wayland", "pipewire"]}
          icon={{ source: Icon.Heartbeat, tintColor: Color.Blue }}
          detail={
            <List.Item.Detail
              markdown={[
                "## System Diagnostics",
                "Runs `freefall doctor` with your `~/.config/freefall/env` loaded to verify:",
                "- Wayland ScreenCast portal & PipeWire capture",
                "- Input monitor (`evdev`) & microphone readiness",
                "- Configured model provider, decider, and STT settings",
                "- Local Brain & Ollama/vLLM server reachability",
              ].join("\n\n")}
            />
          }
          actions={
            <ActionPanel>
              <Action.Push
                title="Run Diagnostics (freefall doctor)"
                icon={Icon.Heartbeat}
                target={<DoctorDetail />}
              />
              <Action
                title="Refresh"
                icon={Icon.ArrowClockwise}
                shortcut={Keyboard.Shortcut.Common.Refresh}
                onAction={() => void refresh()}
              />
            </ActionPanel>
          }
        />
      </List.Section>

      <List.Section title="Recent Runs" subtitle={`${data?.runs.length ?? 0} recorded`}>
        {data && data.runs.length === 0 ? (
          <List.Item
            id="no-runs"
            title="No recorded Vicinae runs yet"
            subtitle="Run a task to see logs here"
            icon={{ source: Icon.Clock, tintColor: Color.SecondaryText }}
            detail={
              <List.Item.Detail markdown="Tasks launched through the Vicinae Freefall extension are logged to `/tmp/freefall-vicinae-runs/` and indexed in `~/.freefall/vicinae-runs.json`." />
            }
            actions={
              <ActionPanel>
                <Action.Push
                  title="New Task..."
                  icon={Icon.Plus}
                  target={
                    <RunTaskForm
                      onRunCreated={() => void refresh()}
                      onOpenDashboard={() => pop()}
                    />
                  }
                />
              </ActionPanel>
            }
          />
        ) : (
          data?.runs.map((run) => {
            const pres = runStatusPresentation(run.status);
            const log = selectedId === `run-${run.id}` ? readRunLog(run.logPath) : "";
            const shortTask = run.task.length > 52 ? `${run.task.slice(0, 49)}...` : run.task;
            return (
              <List.Item
                key={run.id}
                id={`run-${run.id}`}
                title={shortTask}
                subtitle={run.privateTarget ? `${run.mode} • ${run.privateTarget}` : run.mode}
                keywords={["run", "history", "log", run.mode, run.task, run.privateTarget ?? ""]}
                icon={{ source: pres.icon, tintColor: pres.color }}
                accessories={[
                  { tag: { value: run.mode, color: Color.Blue } },
                  { tag: { value: pres.label, color: pres.color } },
                  { text: formatRelativeTime(run.createdAt) },
                ]}
                detail={
                  <List.Item.Detail
                    markdown={`## ${run.task}\n\n${formatCodeBlock(
                      log,
                      `Log file not found (${run.logPath})`,
                    )}`}
                    metadata={
                      <List.Item.Detail.Metadata>
                        <List.Item.Detail.Metadata.TagList title="Status">
                          <List.Item.Detail.Metadata.TagList.Item text={pres.label} color={pres.color} />
                          <List.Item.Detail.Metadata.TagList.Item text={run.mode} color={Color.Blue} />
                        </List.Item.Detail.Metadata.TagList>
                        {run.privateTarget ? (
                          <List.Item.Detail.Metadata.Label
                            title="Target (--private)"
                            text={run.privateTarget}
                          />
                        ) : null}
                        <List.Item.Detail.Metadata.Label
                          title="Resolution / Limit"
                          text={`${run.maxWidth}px • ${run.seconds}s`}
                        />
                        {run.exitCode !== undefined && run.exitCode !== null ? (
                          <List.Item.Detail.Metadata.Label
                            title="Exit Code"
                            text={String(run.exitCode)}
                          />
                        ) : null}
                        <List.Item.Detail.Metadata.Label
                          title="Started"
                          text={new Date(run.createdAt).toLocaleString()}
                        />
                        {run.finishedAt ? (
                          <List.Item.Detail.Metadata.Label
                            title="Finished"
                            text={new Date(run.finishedAt).toLocaleString()}
                          />
                        ) : null}
                        <List.Item.Detail.Metadata.Label title="Log Path" text={run.logPath} />
                      </List.Item.Detail.Metadata>
                    }
                  />
                }
                actions={
                  <ActionPanel>
                    <ActionPanel.Section title="Run Actions">
                      <Action
                        title="Re-run Task"
                        icon={Icon.Repeat}
                        onAction={() => void handleRerunTask(run, false)}
                      />
                      {supportsLiveOutput(run.mode) && (
                        <Action
                          title="Re-run & View Live Output"
                          icon={Icon.Terminal}
                          shortcut={{ modifiers: ["cmd", "shift"], key: "return" }}
                          onAction={() => void handleRerunTask(run, true)}
                        />
                      )}
                      <Action.Push
                        title="Edit in Form"
                        icon={Icon.Pencil}
                        shortcut={Keyboard.Shortcut.Common.Edit}
                        target={
                          <RunTaskForm
                            initialValues={{
                              task: run.task,
                              mode: run.mode,
                              privateTarget: run.privateTarget,
                              maxWidth: String(run.maxWidth),
                              seconds: String(run.seconds),
                            }}
                            onRunCreated={() => void refresh()}
                            onOpenDashboard={() => pop()}
                          />
                        }
                      />
                    </ActionPanel.Section>
                    <ActionPanel.Section title="Logs & History">
                      <Action.CopyToClipboard
                        title="Copy Log"
                        content={log || run.logPath}
                        shortcut={Keyboard.Shortcut.Common.Copy}
                      />
                      <Action.CopyToClipboard title="Copy Task Prompt" content={run.task} />
                      <Action
                        title="Refresh"
                        icon={Icon.ArrowClockwise}
                        shortcut={Keyboard.Shortcut.Common.Refresh}
                        onAction={() => void refresh()}
                      />
                      <Action
                        title="Clear History"
                        icon={Icon.Trash}
                        style={Action.Style.Destructive}
                        shortcut={Keyboard.Shortcut.Common.RemoveAll}
                        onAction={() => void handleClearHistory()}
                      />
                    </ActionPanel.Section>
                  </ActionPanel>
                }
              />
            );
          })
        )}
      </List.Section>

      <List.Section title="Logs & Recorded Traces">
        <List.Item
          id="log-brain"
          title="Brain Log"
          subtitle={config?.brainLogPath ?? "/tmp/freefall-drive-brain-18765.log"}
          keywords={["log", "brain", "server", "tail"]}
          icon={{ source: Icon.Terminal, tintColor: Color.Blue }}
          accessories={
            data?.brainLog.exists
              ? [{ text: formatBytes(data.brainLog.sizeBytes) }]
              : [{ text: "Not found" }]
          }
          detail={
            <List.Item.Detail
              markdown={`## Brain Log\n\n${formatCodeBlock(
                data?.brainLog.content ?? "",
                "Brain log file does not exist yet.",
              )}`}
              metadata={
                <List.Item.Detail.Metadata>
                  <List.Item.Detail.Metadata.Label
                    title="Path"
                    text={config?.brainLogPath ?? "/tmp/freefall-drive-brain-18765.log"}
                  />
                  <List.Item.Detail.Metadata.Label
                    title="Size"
                    text={data?.brainLog.exists ? formatBytes(data.brainLog.sizeBytes) : "0 B"}
                  />
                </List.Item.Detail.Metadata>
              }
            />
          }
          actions={
            <ActionPanel>
              <Action.CopyToClipboard
                title="Copy Brain Log"
                content={data?.brainLog.content ?? ""}
                shortcut={Keyboard.Shortcut.Common.Copy}
              />
              <Action
                title="Refresh"
                icon={Icon.ArrowClockwise}
                shortcut={Keyboard.Shortcut.Common.Refresh}
                onAction={() => void refresh()}
              />
              <Action
                title="Restart Brain"
                icon={Icon.RotateClockwise}
                onAction={() => void handleRestartBrain()}
              />
            </ActionPanel>
          }
        />

        <List.Item
          id="log-talk"
          title="Voice Talk Log"
          subtitle={config?.talkLogPath ?? "/tmp/freefall-talk.log"}
          keywords={["log", "voice", "talk", "stt", "tail"]}
          icon={{ source: Icon.SpeechBubble, tintColor: Color.Purple }}
          accessories={
            data?.talkLog.exists
              ? [{ text: formatBytes(data.talkLog.sizeBytes) }]
              : [{ text: "Not found" }]
          }
          detail={
            <List.Item.Detail
              markdown={`## Voice Talk Log\n\n${formatCodeBlock(
                data?.talkLog.content ?? "",
                "Voice talk log does not exist yet.",
              )}`}
              metadata={
                <List.Item.Detail.Metadata>
                  <List.Item.Detail.Metadata.Label
                    title="Path"
                    text={config?.talkLogPath ?? "/tmp/freefall-talk.log"}
                  />
                  <List.Item.Detail.Metadata.Label
                    title="Size"
                    text={data?.talkLog.exists ? formatBytes(data.talkLog.sizeBytes) : "0 B"}
                  />
                </List.Item.Detail.Metadata>
              }
            />
          }
          actions={
            <ActionPanel>
              <Action.CopyToClipboard
                title="Copy Voice Log"
                content={data?.talkLog.content ?? ""}
                shortcut={Keyboard.Shortcut.Common.Copy}
              />
              <Action
                title="Toggle Voice Recording"
                icon={Icon.Microphone}
                onAction={() => void handleVoiceToggle()}
              />
              <Action
                title="Refresh"
                icon={Icon.ArrowClockwise}
                shortcut={Keyboard.Shortcut.Common.Refresh}
                onAction={() => void refresh()}
              />
            </ActionPanel>
          }
        />

        {data?.jsonlRuns.map((file) => {
          const preview = readLogTail(file.path, 40);
          return (
            <List.Item
              key={file.path}
              id={`jsonl-${file.path}`}
              title={file.name}
              subtitle="Recorded JSONL trace"
              keywords={["jsonl", "replay", "timing", "trace", file.name]}
              icon={{ source: Icon.Clock, tintColor: Color.Yellow }}
              accessories={[
                { text: formatBytes(file.sizeBytes) },
                { text: formatRelativeTime(file.mtimeMs) },
              ]}
              detail={
                <List.Item.Detail
                  markdown={`## ${file.name}\n\n${formatCodeBlock(preview.content, "Empty JSONL file.")}`}
                  metadata={
                    <List.Item.Detail.Metadata>
                      <List.Item.Detail.Metadata.Label title="Path" text={file.path} />
                      <List.Item.Detail.Metadata.Label
                        title="Size"
                        text={formatBytes(file.sizeBytes)}
                      />
                      <List.Item.Detail.Metadata.Label
                        title="Modified"
                        text={new Date(file.mtimeMs).toLocaleString()}
                      />
                    </List.Item.Detail.Metadata>
                  }
                />
              }
              actions={
                <ActionPanel>
                  <Action.Push
                    title="Replay Timing Table (freefall replay)"
                    icon={Icon.Play}
                    target={<JsonlReplayDetail file={file} />}
                  />
                  <Action.CopyToClipboard
                    title="Copy JSONL Path"
                    content={file.path}
                    shortcut={Keyboard.Shortcut.Common.Copy}
                  />
                  <Action
                    title="Refresh"
                    icon={Icon.ArrowClockwise}
                    shortcut={Keyboard.Shortcut.Common.Refresh}
                    onAction={() => void refresh()}
                  />
                </ActionPanel>
              }
            />
          );
        })}
      </List.Section>
    </List>
  );
}
