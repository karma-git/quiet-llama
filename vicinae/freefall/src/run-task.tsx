import type { LaunchProps } from "@vicinae/api";
import { RunTaskForm } from "./components/RunTaskForm";

interface RunTaskArguments {
  task?: string;
}

export default function RunTaskCommand(props: LaunchProps<{ arguments: RunTaskArguments }>) {
  const prefillTask = props.arguments?.task?.trim() || props.fallbackText?.trim() || "";
  return <RunTaskForm initialValues={prefillTask ? { task: prefillTask } : undefined} />;
}
