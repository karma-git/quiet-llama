import { Action, ActionPanel, Color, Detail, Icon, Keyboard } from "@vicinae/api";
import { useCallback, useEffect, useState } from "react";
import {
  formatBytes,
  formatCodeBlock,
  runReplayJsonl,
  type CommandResult,
  type JsonlRunFile,
} from "../freefall";

interface JsonlReplayDetailProps {
  file: JsonlRunFile;
}

export function JsonlReplayDetail({ file }: JsonlReplayDetailProps) {
  const [isLoading, setIsLoading] = useState(true);
  const [result, setResult] = useState<CommandResult | null>(null);

  const loadReplay = useCallback(async () => {
    setIsLoading(true);
    try {
      const res = await runReplayJsonl(file.path);
      setResult(res);
    } finally {
      setIsLoading(false);
    }
  }, [file.path]);

  useEffect(() => {
    void loadReplay();
  }, [loadReplay]);

  const markdown = isLoading
    ? `# ${file.name}\n\nRunning \`freefall replay\`...`
    : `# ${file.name}\n\n${formatCodeBlock(result?.output ?? "", "No replay output.")}`;

  return (
    <Detail
      isLoading={isLoading}
      navigationTitle={`Replay: ${file.name}`}
      markdown={markdown}
      metadata={
        <Detail.Metadata>
          <Detail.Metadata.TagList title="Status">
            {isLoading ? (
              <Detail.Metadata.TagList.Item text="Loading" color={Color.Blue} />
            ) : result?.ok ? (
              <Detail.Metadata.TagList.Item text="OK" color={Color.Green} />
            ) : (
              <Detail.Metadata.TagList.Item text={`Exit ${result?.exitCode ?? 1}`} color={Color.Red} />
            )}
          </Detail.Metadata.TagList>
          <Detail.Metadata.Label title="File" text={file.name} />
          <Detail.Metadata.Label title="Size" text={formatBytes(file.sizeBytes)} />
          <Detail.Metadata.Label title="Path" text={file.path} />
        </Detail.Metadata>
      }
      actions={
        <ActionPanel>
          <Action
            title="Refresh Replay"
            icon={Icon.ArrowClockwise}
            shortcut={Keyboard.Shortcut.Common.Refresh}
            onAction={() => void loadReplay()}
          />
          {result?.output ? (
            <Action.CopyToClipboard
              title="Copy Replay Output"
              content={result.output}
              shortcut={Keyboard.Shortcut.Common.Copy}
            />
          ) : null}
          <Action.CopyToClipboard title="Copy File Path" content={file.path} />
        </ActionPanel>
      }
    />
  );
}
