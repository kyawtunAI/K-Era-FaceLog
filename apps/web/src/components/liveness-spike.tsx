"use client";

import { useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { yawDegreesFromMatrix } from "@/lib/face-pose";

const WASM =
  "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.3.0/wasm";
const MODEL =
  "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task";

type Sample = {
  blinkLeft: number | null;
  blinkRight: number | null;
  yaw: number | null;
  fps: number;
  faces: number;
  delegate: string;
  note: string;
};

const emptySample: Sample = {
  blinkLeft: null,
  blinkRight: null,
  yaw: null,
  fps: 0,
  faces: 0,
  delegate: "",
  note: "",
};

export function LivenessSpike() {
  const t = useTranslations("liveness");
  const videoRef = useRef<HTMLVideoElement>(null);
  const stopRef = useRef<() => void>(() => {});
  const [running, setRunning] = useState(false);
  const [status, setStatus] = useState<"idle" | "loading" | "running" | "error">("idle");
  const [error, setError] = useState<string | null>(null);
  const [sample, setSample] = useState<Sample>(emptySample);

  useEffect(() => {
    return () => {
      stopRef.current();
    };
  }, []);

  async function start() {
    setError(null);
    setStatus("loading");
    if (!navigator.mediaDevices?.getUserMedia) {
      setStatus("error");
      setError(t("cameraError"));
      return;
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: 640 },
        audio: false,
      });
    } catch {
      setStatus("error");
      setError(t("cameraError"));
      return;
    }
    let stopped = false;
    stopRef.current = () => {
      stopped = true;
      stream.getTracks().forEach((track) => track.stop());
    };

    const video = videoRef.current;
    if (!video || stopped) {
      stopRef.current();
      setStatus("idle");
      return;
    }
    video.srcObject = stream;
    await video.play();

    let landmarker: { close: () => void; detectForVideo: (frame: HTMLVideoElement, time: number) => FaceResult };
    let delegate = "GPU";
    try {
      const vision = await import("@mediapipe/tasks-vision");
      try {
        landmarker = await createLandmarker(vision, "GPU");
      } catch {
        delegate = "CPU";
        landmarker = await createLandmarker(vision, "CPU");
      }
    } catch {
      stopRef.current();
      if (!stopped) {
        setStatus("error");
        setError(t("modelError"));
      }
      return;
    }
    if (stopped) {
      landmarker.close();
      return;
    }

    let frame = 0;
    const marks: number[] = [];
    let lastPaint = 0;
    const loop = (now: number) => {
      frame = window.requestAnimationFrame(loop);
      if (video.readyState < 2) {
        return;
      }
      const result = landmarker.detectForVideo(video, now);
      marks.push(now);
      while (marks.length > 0 && now - (marks[0] ?? now) > 1000) {
        marks.shift();
      }
      const faces = result.faceLandmarks?.length ?? 0;
      const next: Sample = {
        blinkLeft: blend(result, "eyeBlinkLeft"),
        blinkRight: blend(result, "eyeBlinkRight"),
        yaw: matrixYaw(result),
        fps: marks.length,
        faces,
        delegate,
        note: faces === 0 ? t("noFace") : "",
      };
      if (now - lastPaint > 100) {
        lastPaint = now;
        setSample(next);
      }
    };
    frame = window.requestAnimationFrame(loop);
    setRunning(true);
    setStatus("running");
    setSample({ ...emptySample, delegate });

    stopRef.current = () => {
      window.cancelAnimationFrame(frame);
      landmarker.close();
      stream.getTracks().forEach((track) => track.stop());
      if (video.srcObject) {
        video.srcObject = null;
      }
    };
  }

  function stop() {
    stopRef.current();
    stopRef.current = () => {};
    setRunning(false);
    setStatus("idle");
    setSample(emptySample);
  }

  return (
    <div className="flex flex-col gap-4">
      <p className="text-muted-foreground">{t("intro")}</p>
      <div className="flex gap-2">
        {running ? (
          <Button type="button" variant="outline" onClick={stop}>
            {t("stop")}
          </Button>
        ) : (
          <Button type="button" onClick={() => void start()} disabled={status === "loading"}>
            {t("start")}
          </Button>
        )}
      </div>
      <p role="status">{statusText(t, status)}</p>
      {error ? (
        <p role="alert" className="text-destructive">
          {error}
        </p>
      ) : null}
      <video
        ref={videoRef}
        className="w-full rounded-lg bg-black"
        playsInline
        autoPlay
        muted
        aria-label={t("title")}
      />
      <dl className="grid grid-cols-2 gap-3 text-sm">
        <Stat label={t("blinkLeft")} value={formatScore(sample.blinkLeft, t("noValue"))} />
        <Stat label={t("blinkRight")} value={formatScore(sample.blinkRight, t("noValue"))} />
        <Stat label={t("yaw")} value={sample.yaw === null ? t("noValue") : sample.yaw.toFixed(1)} />
        <Stat label={t("fps")} value={String(sample.fps)} />
        <Stat label={t("faces")} value={String(sample.faces)} />
        <Stat label={t("delegate")} value={sample.delegate || t("noValue")} />
      </dl>
      {sample.note ? <p>{sample.note}</p> : null}
      <p className="text-sm text-muted-foreground">{t("phoneNote")}</p>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border px-3 py-2">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="text-lg font-medium">{value}</dd>
    </div>
  );
}

function statusText(
  t: ReturnType<typeof useTranslations<"liveness">>,
  status: "idle" | "loading" | "running" | "error",
) {
  if (status === "loading") {
    return t("statusLoading");
  }
  if (status === "running") {
    return t("statusRunning");
  }
  if (status === "error") {
    return t("cameraError");
  }
  return t("statusIdle");
}

function formatScore(value: number | null, empty: string) {
  if (value === null) {
    return empty;
  }
  return value.toFixed(2);
}

type FaceResult = {
  faceLandmarks?: unknown[];
  faceBlendshapes?: { categories?: { categoryName?: string; score?: number }[] }[];
  facialTransformationMatrixes?: { data?: number[] }[];
};

async function createLandmarker(
  vision: typeof import("@mediapipe/tasks-vision"),
  delegate: "GPU" | "CPU",
) {
  const fileset = await vision.FilesetResolver.forVisionTasks(WASM);
  return vision.FaceLandmarker.createFromOptions(fileset, {
    baseOptions: { modelAssetPath: MODEL, delegate },
    runningMode: "VIDEO",
    numFaces: 1,
    outputFaceBlendshapes: true,
    outputFacialTransformationMatrixes: true,
  });
}

function blend(result: FaceResult, name: string): number | null {
  const categories = result.faceBlendshapes?.[0]?.categories ?? [];
  const found = categories.find((item) => item.categoryName === name);
  return typeof found?.score === "number" ? found.score : null;
}

function matrixYaw(result: FaceResult): number | null {
  const data = result.facialTransformationMatrixes?.[0]?.data;
  if (!data) {
    return null;
  }
  return yawDegreesFromMatrix(data);
}
