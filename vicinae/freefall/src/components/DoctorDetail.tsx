import { Action, ActionPanel, Color, Detail, Icon, Keyboard, Toast, showToast } from "@vicinae/api";
import { useCallback, useEffect, useState } from "react";
import { formatCodeBlock, runDoctor, type CommandResult } from "../freefall";

export function DoctorDetail() {
  const [isLoading, setIsLoading] = useState(true);
  const [result, setResult] = useState<CommandResult | null>(null);
  const [checkedAt, setCheckedAt] = useState<string>("");

  const execute = useCallback(async () => {
    setIsLoading(true);
    try {
      const res = await runDoctor();
      setResult(res);
      setCheckedAt(new Date().toLocaleTimeString());
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      setResult({ ok: false, exitCode: 1, output: message });
      await showToast({
        style: Toast.Style.Failure,
        title: "Diagnostics failed",
        message,
      });
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void execute();
  }, [execute]);

  const markdown = isLoading
    ? "# Freefall Diagnostics\n\nRunning `freefall doctor` with `~/.config/freefall/env`..."
    : `# Freefall Diagnostics\n\n${formatCodeBlock(result?.output ?? "", "No output returned by freefall doctor.")}`;

  return (
    <Detail
      isLoading={isLoading}
      navigationTitle="Freefall Diagnostics"
      markdown={markdown}
      metadata={
        <Detail.Metadata>
          <Detail.Metadata.TagList title="Status">
            {isLoading ? (
              <Detail.Metadata.TagList.Item text="Running" color={Color.Blue} />
            ) : result?.ok ? (
              <Detail.Metadata.TagList.Item text="Completed" color={Color.Green} />
            ) : (
              <Detail.Metadata.TagList.Item text={`Exit ${result?.exitCode ?? 1}`} color={Color.Red} />
            )}
          </Detail.Metadata.TagList>
          <Detail.Metadata.Label title="Command" text="freefall doctor" />
          {checkedAt ? <Detail.Metadata.Label title="Checked At" text={checkedAt} /> : null}
        </Detail.Metadata>
      }
      actions={
        <ActionPanel>
          <Action
            title="Re-run Diagnostics"
            icon={Icon.ArrowClockwise}
            shortcut={Keyboard.Shortcut.Common.Refresh}
            onAction={() => void execute()}
          />
          {result?.output ? (
            <Action.CopyToClipboard
              title="Copy Diagnostic Report"
              content={result.output}
              shortcut={Keyboard.Shortcut.Common.Copy}
            />
          ) : null}
        </ActionPanel>
      }
    />
  );
}
