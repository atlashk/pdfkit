"use client";

import { useEffect, useRef, useState } from "react";
import { CheckCircle2, AlertCircle, X } from "lucide-react";
import { toast } from "sonner";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { downloadResult, pollJob, submitJob } from "@/lib/api";
import type { JobState } from "@/lib/api";
import type { Tool, ToolField } from "@/lib/tools";

interface Props {
  tool: Tool;
}

const STATE_LABEL: Record<JobState, string> = {
  pending: "Queued…",
  processing: "Processing…",
  done: "Done",
  error: "Failed",
};

function formatBytes(bytes: number): string {
  if (bytes === 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const value = bytes / Math.pow(1024, i);
  return `${value.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

export function ToolRunner({ tool }: Props) {
  const [files, setFiles] = useState<File[]>([]);
  const [values, setValues] = useState<Record<string, string | boolean>>(() =>
    Object.fromEntries(
      tool.fields.map((f) => [
        f.name,
        f.type === "checkbox" ? Boolean(f.defaultValue) : String(f.defaultValue ?? ""),
      ]),
    ),
  );
  const [state, setState] = useState<JobState | null>(null);
  const [result, setResult] = useState<{
    ok: boolean;
    title: string;
    message: string;
  } | null>(null);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  function stopTimer() {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  }

  // Advance a simulated progress bar toward a ceiling. The backend only reports
  // coarse states (pending/processing/done), so we ease toward 90% while it
  // works and snap to 100% when the result is ready.
  function startProgress() {
    stopTimer();
    setProgress(8);
    timerRef.current = setInterval(() => {
      setProgress((p) => (p >= 90 ? p : Math.min(90, p + Math.max(0.5, (90 - p) * 0.08))));
    }, 300);
  }

  useEffect(() => () => stopTimer(), []);

  function setValue(name: string, value: string | boolean) {
    setValues((prev) => ({ ...prev, [name]: value }));
  }

  function removeFile(index: number) {
    setFiles((prev) => {
      const next = prev.filter((_, i) => i !== index);
      if (next.length === 0 && inputRef.current) {
        inputRef.current.value = "";
      }
      return next;
    });
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (files.length === 0) {
      toast.error("Please choose a file first.");
      return;
    }

    const form = new FormData();
    if (tool.multiple) {
      files.forEach((f) => form.append(tool.fileField, f));
    } else {
      form.append(tool.fileField, files[0]);
    }
    for (const field of tool.fields) {
      const v = values[field.name];
      if (field.type === "checkbox") {
        form.append(field.name, v ? "true" : "false");
      } else if (String(v).trim() !== "") {
        form.append(field.name, String(v));
      }
    }

    setBusy(true);
    setState("pending");
    setResult(null);
    startProgress();
    try {
      const jobId = await submitJob(tool.endpoint, form);
      const status = await pollJob(jobId, {
        intervalMs: 1000,
        onStatus: (s) => setState(s.state),
      });
      setState(status.state);
      stopTimer();
      if (status.state === "done") {
        setProgress(100);
        downloadResult(jobId, status.filename);
        const message = "Your file is ready — download started.";
        setResult({ ok: true, title: "Success", message });
      } else {
        const message = status.error || "The job failed.";
        setResult({ ok: false, title: "Failed", message });
        toast.error(message);
      }
    } catch (err) {
      stopTimer();
      setState("error");
      const message = err instanceof Error ? err.message : "Request failed.";
      setResult({ ok: false, title: "Failed", message });
      toast.error(message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-6" autoComplete="off">
      {result && (
        <Alert variant={result.ok ? "success" : "destructive"}>
          {result.ok ? <CheckCircle2 /> : <AlertCircle />}
          <AlertTitle>{result.title}</AlertTitle>
          <AlertDescription>{result.message}</AlertDescription>
        </Alert>
      )}

      <div className="space-y-2">
        <Label htmlFor="file-input">
          {tool.multiple ? "Files" : "File"}
          <span className="text-destructive"> *</span>
        </Label>
        <Input
          id="file-input"
          ref={inputRef}
          type="file"
          accept={tool.accept}
          multiple={tool.multiple}
          required
          autoComplete="off"
          onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
          className="cursor-pointer"
        />
        {files.length > 0 && (
          <ul className="mt-2 space-y-1">
            {files.map((file, index) => (
              <li
                key={`${file.name}-${index}`}
                className="flex items-center gap-2 rounded-md border bg-muted/40 px-3 py-2 text-sm"
              >
                <span className="min-w-0 flex-1 truncate" title={file.name}>
                  {file.name}
                </span>
                <span className="shrink-0 text-xs text-muted-foreground">
                  {formatBytes(file.size)}
                </span>
                <button
                  type="button"
                  onClick={() => removeFile(index)}
                  aria-label={`Remove ${file.name}`}
                  className="shrink-0 rounded-sm text-muted-foreground hover:text-destructive"
                >
                  <X className="size-4" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      {tool.fields.map((field) => (
        <FieldControl
          key={field.name}
          field={field}
          value={values[field.name]}
          onChange={(v) => setValue(field.name, v)}
        />
      ))}

      <div className="space-y-3">
        <Button type="submit" disabled={busy}>
          {busy ? STATE_LABEL[state ?? "pending"] : "Submit"}
        </Button>
        {(busy || state === "done") && (
          <div className="space-y-1.5">
            <Progress value={progress} />
            <div className="flex items-center justify-between text-xs">
              <span
                className={
                  state === "error" ? "text-destructive" : "text-muted-foreground"
                }
              >
                {STATE_LABEL[state ?? "pending"]}
              </span>
              <span className="text-muted-foreground tabular-nums">
                {Math.round(progress)}%
              </span>
            </div>
          </div>
        )}
      </div>
    </form>
  );
}

function FieldControl({
  field,
  value,
  onChange,
}: {
  field: ToolField;
  value: string | boolean;
  onChange: (value: string | boolean) => void;
}) {
  if (field.type === "checkbox") {
    return (
      <div className="flex items-center gap-2">
        <Checkbox
          id={field.name}
          checked={Boolean(value)}
          onCheckedChange={(c) => onChange(Boolean(c))}
        />
        <Label htmlFor={field.name} className="font-normal">
          {field.label}
          {field.required && <span className="text-destructive"> *</span>}
        </Label>
      </div>
    );
  }

  if (field.type === "select") {
    return (
      <div className="space-y-2">
        <Label htmlFor={field.name}>
          {field.label}
          {field.required && <span className="text-destructive"> *</span>}
        </Label>
        <Select value={String(value)} onValueChange={(v) => onChange(v ?? "")}>
          <SelectTrigger id={field.name} className="w-full">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {field.options?.map((opt) => (
              <SelectItem key={opt.value} value={opt.value}>
                {opt.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <Label htmlFor={field.name}>
        {field.label}
        {field.required && <span className="text-destructive"> *</span>}
      </Label>
      <Input
        id={field.name}
        type={field.type === "password" ? "password" : field.type === "number" ? "number" : "text"}
        placeholder={field.placeholder}
        value={String(value)}
        required={field.required}
        autoComplete={field.type === "password" ? "new-password" : "off"}
        {...(field.type === "password"
          ? { "data-lpignore": "true", "data-1p-ignore": "true", "data-form-type": "other" }
          : {})}
        min={field.type === "number" ? field.min : undefined}
        max={field.type === "number" ? field.max : undefined}
        step={field.type === "number" ? field.step : undefined}
        onChange={(e) => onChange(e.target.value)}
      />
      {field.help && <p className="text-xs text-muted-foreground">{field.help}</p>}
    </div>
  );
}
