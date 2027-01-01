import {
  Action,
  ActionPanel,
  Alert,
  Clipboard,
  Color,
  Detail,
  Icon,
  Keyboard,
  List,
  Toast,
  confirmAlert,
  environment,
  open,
  showToast,
  useNavigation,
} from "@vicinae/api";
import { useCallback, useEffect, useRef, useState } from "react";
import { duration, recorder, transcriptBlock, type Dashboard, type Recording } from "./client";

const api = recorder(environment.assetsPath);
const shortcuts = Keyboard.Shortcut.Common;

function message(error: unknown) {
  return error instanceof Error ? error.message : String(error);
}

async function notifyFailure(error: unknown) {
  await showToast({ style: Toast.Style.Failure, title: "Audio Recorder", message: message(error) });
}

function RecordingActions({ file, refresh }: { file: Recording; refresh: () => Promise<void> }) {
  const { push } = useNavigation();

  async function useFile(action: "open" | "file" | "path") {
    const { path } = await api.show(file.id);
    if (action === "open") return open(path);
    await Clipboard.copy(action === "file" ? { file: path } : path, { concealed: true });
    await showToast({ title: action === "file" ? "File copied" : "Path copied" });
  }

  async function remove() {
    const confirmed = await confirmAlert({
      title: "Delete recording permanently?",
      message: file.path,
      primaryAction: { title: "Delete", style: Alert.ActionStyle.Destructive },
      dismissAction: { title: "Cancel" },
      rememberUserChoice: false,
    });
    if (!confirmed) return;
    await api.delete(file.id);
    await refresh();
  }

  async function transcribe() {
    const toast = await showToast({ style: Toast.Style.Animated, title: "Transcribing locally…" });
    try {
      const { text } = await api.transcribe(file.id);
      push(
        <Detail
          navigationTitle="Transcript"
          markdown={transcriptBlock(text)}
          actions={
            <ActionPanel>
              <Action.CopyToClipboard title="Copy Transcript" content={text} concealed />
            </ActionPanel>
          }
        />,
      );
    } finally {
      await toast.hide();
    }
  }

  return (
    <ActionPanel>
      <Action title="Open Recording" icon={Icon.Play} onAction={() => useFile("open").catch(notifyFailure)} />
      <Action
        title="Copy File"
        icon={Icon.CopyClipboard}
        shortcut={shortcuts.Copy}
        onAction={() => useFile("file").catch(notifyFailure)}
      />
      <Action
        title="Copy Path"
        icon={Icon.Folder}
        shortcut={shortcuts.CopyPath}
        onAction={() => useFile("path").catch(notifyFailure)}
      />
      <Action
        title="Transcribe"
        icon={Icon.Text}
        shortcut={{ modifiers: ["ctrl"], key: "t" }}
        onAction={() => transcribe().catch(notifyFailure)}
      />
      <Action
        title="Delete Recording"
        style={Action.Style.Destructive}
        icon={Icon.Trash}
        shortcut={shortcuts.Remove}
        onAction={() => remove().catch(notifyFailure)}
      />
    </ActionPanel>
  );
}

export default function Recorder() {
  const [data, setData] = useState<Dashboard>();
  const [error, setError] = useState("");
  const [choice, setChoice] = useState("");
  const [busy, setBusy] = useState(false);
  const latest = useRef(0);
  const refreshing = useRef(false);

  const refresh = useCallback(async () => {
    const request = ++latest.current;
    refreshing.current = true;
    try {
      const next = await api.dashboard();
      if (request === latest.current) {
        setData(next);
        setError("");
      }
    } catch (e) {
      if (request === latest.current) setError(message(e));
    } finally {
      if (request === latest.current) refreshing.current = false;
    }
  }, []);

  useEffect(() => {
    void refresh();
    // A background tick must never supersede an explicit post-action read.
    const timer = setInterval(() => {
      if (!refreshing.current) void refresh();
    }, 1000);
    return () => {
      clearInterval(timer);
      latest.current++;
    };
  }, [refresh]);

  const active = data?.session;
  const sources = data?.sources ?? [];
  const selected = sources.find((s) => s.name === (choice || data?.default));
  const missing = Boolean(choice && !selected);
  const input = active?.source.label ?? selected?.label ?? (choice || "System Default");
  const unavailable =
    data?.inputError || (data && !selected ? "Microphone unavailable. Select another input." : "");
  const title = active ? "Stop Recording" : "Start Recording";
  const icon = active ? Icon.StopFilled : Icon.CircleFilled;

  async function control() {
    if (busy) return;
    setBusy(true);
    try {
      if (active) await api.stop(active.id);
      else await api.start(choice);
    } catch (e) {
      await notifyFailure(e);
    } finally {
      await refresh();
      setBusy(false);
    }
  }

  return (
    <List
      isLoading={busy || (!data && !error)}
      searchBarPlaceholder="Search recordings"
      searchBarAccessory={
        !active && data ? (
          <List.Dropdown
            tooltip="Microphone"
            value={choice || "@default"}
            onChange={(v) => setChoice(v === "@default" ? "" : v)}
          >
            <List.Dropdown.Item value="@default" title="System Default" />
            {missing && <List.Dropdown.Item value={choice} title={choice + " (unavailable)"} />}
            {sources.map((s) => (
              <List.Dropdown.Item
                key={s.name}
                value={s.name}
                title={
                  sources.some((other) => other.label === s.label && other.name !== s.name)
                    ? s.label + " (" + s.name + ")"
                    : s.label
                }
              />
            ))}
          </List.Dropdown>
        ) : undefined
      }
    >
      <List.Section title={active ? "Recording" : "Microphone"}>
        <List.Item
          id="control"
          title={title}
          subtitle={input}
          icon={{ source: icon, tintColor: Color.Red }}
          accessories={[{ text: duration(active?.elapsed ?? 0) }]}
          actions={
            <ActionPanel>
              {!busy && (active || (selected && !error)) && (
                <Action title={title} icon={icon} onAction={control} />
              )}
              <Action
                title="Refresh Inputs"
                icon={Icon.ArrowClockwise}
                shortcut={shortcuts.Refresh}
                onAction={refresh}
              />
            </ActionPanel>
          }
        />
        {(error || data?.warning || unavailable) && (
          <List.Item id="warning" title={error || data?.warning || unavailable || ""} icon={Icon.Warning} />
        )}
      </List.Section>
      <List.Section title="Recent recordings">
        {data?.files.map((file) => (
          <List.Item
            key={file.id}
            id={file.id}
            icon={Icon.Waveform}
            title={new Date(file.timestamp).toLocaleString()}
            keywords={[file.path]}
            accessories={[{ text: file.duration < 1 ? "<1s" : duration(file.duration) }]}
            actions={<RecordingActions file={file} refresh={refresh} />}
          />
        ))}
      </List.Section>
    </List>
  );
}
