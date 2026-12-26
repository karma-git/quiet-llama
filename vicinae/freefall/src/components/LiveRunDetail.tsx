import { Action, ActionPanel, Color, Detail, Icon, Keyboard, Toast, showToast } from "@vicinae/api";
import { useEffect, useRef, useState } from "react";
import {
  formatCodeBlock,
  launchTaskInteractive,
  readLogTail,
  stopAgent,
  type InteractiveRunHandle,
  type RunRecord,
  type TaskInput,
} from "../freefall";

interface LiveRunDetailProps {
  input: TaskInput;
  onFinished?: () => void;
}

function statusTag(status: RunRecord["status"] | "starting"): { text: string; color: Color } {
  switch (status) {
    case "starting":
      return { text: "Warming Brain", color: Color.Blue };
    case "running":
      return { text: "Running", color: Color.Blue };
    case "succeeded":
      return { text: "Succeeded", color: Color.Green };
    case "stopped":
      return { text: "Stopped", color: Color.Yellow };
    case "failed":
      return { text: "Failed", color: Color.Red };
  }
}

export function LiveRunDetail({ input, onFinished }: LiveRunDetailProps) {
  const [record, setRecord] = useState<RunRecord | null>(null);
  const [output, setOutput] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isRunning, setIsRunning] = useState(true);
  const handleRef = useRef<InteractiveRunHandle | null>(null);

  useEffect(() => {
    let cancelled = false;

    const start = async () => {
      try {
        const handle = await launchTaskInteractive(input, {
          onOutput: (chunk) => {
            if (!cancelled) {
              setOutput((prev) => prev + chunk);
            }
          },
        });
        if (cancelled) {
          handle.stop();
          return;
        }
        handleRef.current = handle;
        setRecord(handle.record);
        const header = readLogTail(handle.record.logPath, 50).content;
        setOutput((prev) => (prev ? prev : header));

        const finished = await handle.done;
        if (!cancelled) {
          setRecord(finished);
          setIsRunning(false);
          const finalTail = readLogTail(finished.logPath, 200).content;
          if (finalTail) {
            setOutput(finalTail);
          }
          onFinished?.();
        }
      } catch (err) {
        if (!cancelled) {
          const message = err instanceof Error ? err.message : String(err);
          setErrorMsg(message);
          setIsRunning(false);
          await showToast({
            style: Toast.Style.Failure,
            title: "Failed to run task",
            message,
          });
        }
      }
    };

    void start();

    return () => {
      cancelled = true;
    };
  }, [input, onFinished]);

  const handleStop = async () => {
    handleRef.current?.stop();
    const res = await stopAgent();
    await showToast({
      style: res.ok ? Toast.Style.Success : Toast.Style.Failure,
      title: res.ok ? "Stop signal sent" : "Stop failed",
      message: res.output || undefined,
    });
  };

  const currentStatus = errorMsg ? "failed" : record ? record.status : "starting";
  const tag = statusTag(currentStatus);

  const markdownParts = [`# ${input.mode.toUpperCase()}: ${input.task}`];
  if (errorMsg) {
    markdownParts.push(`**Error:** ${errorMsg}`);
  }
  markdownParts.push(
    formatCodeBlock(
      output,
      isRunning ? "Starting warm Brain and waiting for Freefall output..." : "No output captured.",
    ),
  );

  return (
    <Detail
      isLoading={isRunning}
      navigationTitle={`Freefall (${input.mode})`}
      markdown={markdownParts.join("\n\n")}
      metadata={
        <Detail.Metadata>
          <Detail.Metadata.TagList title="Status">
            <Detail.Metadata.TagList.Item text={tag.text} color={tag.color} />
          </Detail.Metadata.TagList>
          <Detail.Metadata.Label title="Mode" text={input.mode} />
          {input.privateTarget ? (
            <Detail.Metadata.Label title="Target (--private)" text={input.privateTarget} />
          ) : null}
          <Detail.Metadata.Label title="Max Width" text={`${input.maxWidth}px`} />
          <Detail.Metadata.Label title="Time Limit" text={`${input.seconds}s`} />
          {record?.exitCode !== undefined && record.exitCode !== null ? (
            <Detail.Metadata.Label title="Exit Code" text={String(record.exitCode)} />
          ) : null}
          {record?.logPath ? <Detail.Metadata.Label title="Log File" text={record.logPath} /> : null}
        </Detail.Metadata>
      }
      actions={
        <ActionPanel>
          {isRunning ? (
            <Action
              title="Stop Running Agent"
              icon={Icon.Stop}
              style={Action.Style.Destructive}
              shortcut={{ modifiers: ["cmd", "shift"], key: "s" }}
              onAction={() => void handleStop()}
            />
          ) : null}
          <Action.CopyToClipboard
            title="Copy Output"
            content={output || errorMsg || ""}
            shortcut={Keyboard.Shortcut.Common.Copy}
          />
          {record?.logPath ? (
            <Action.CopyToClipboard title="Copy Log Path" content={record.logPath} />
          ) : null}
        </ActionPanel>
      }
    />
  );
}
