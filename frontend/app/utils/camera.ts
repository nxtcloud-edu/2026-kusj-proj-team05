const VIRTUAL_CAMERA = /obs|virtual|snap camera|manycam|xsplit|droidcam/i;
const FILTERED_CAMERA = /nvidia broadcast|broadcast/i;
const STORAGE_KEY = "cameraId";

export type Camera = { id: string; label: string };

export async function startCamera(video: HTMLVideoElement, deviceId?: string) {
  stopCamera(video);
  const source = deviceId ? { deviceId: { exact: deviceId } } : { facingMode: "user" };
  const stream = await navigator.mediaDevices.getUserMedia({
    video: { width: { ideal: 1280 }, height: { ideal: 960 }, ...source },
    audio: false,
  });
  video.srcObject = stream;
  await video.play();
  return stream;
}

export function stopCamera(video: HTMLVideoElement) {
  (video.srcObject as MediaStream | null)?.getTracks().forEach((t) => t.stop());
  video.srcObject = null;
}

const currentDevice = (video: HTMLVideoElement) =>
  (video.srcObject as MediaStream | null)?.getVideoTracks()[0]?.getSettings().deviceId;

const rank = (d: MediaDeviceInfo) => (VIRTUAL_CAMERA.test(d.label) ? 2 : FILTERED_CAMERA.test(d.label) ? 1 : 0);

async function listCameras() {
  return (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "videoinput");
}

async function pickBest(video: HTMLVideoElement, cameras: MediaDeviceInfo[]) {
  if (localStorage.getItem(STORAGE_KEY)) return;
  const active = cameras.find((d) => d.deviceId === currentDevice(video));
  const best = [...cameras].sort((a, b) => rank(a) - rank(b))[0];
  if (!best || (active && rank(best) >= rank(active))) return;
  try {
    await startCamera(video, best.deviceId);
  } catch {
    if (active) await startCamera(video, active.deviceId);
  }
}

export async function setupCamera(video: HTMLVideoElement, onList: (cameras: Camera[], current: string) => void) {
  const saved = localStorage.getItem(STORAGE_KEY);
  try {
    await startCamera(video, saved || undefined);
  } catch (e) {
    if (!saved) throw e;
    localStorage.removeItem(STORAGE_KEY);
    await startCamera(video);
  }
  const refresh = async () => {
    const cameras = await listCameras();
    if (!cameras.some((d) => d.deviceId === currentDevice(video))) localStorage.removeItem(STORAGE_KEY);
    await pickBest(video, cameras);
    onList(cameras.map((d, i) => ({ id: d.deviceId, label: d.label || `카메라 ${i + 1}` })), currentDevice(video) ?? "");
  };
  await refresh();
  const onChange = () => refresh().catch(() => {});
  navigator.mediaDevices.addEventListener("devicechange", onChange);
  return () => navigator.mediaDevices.removeEventListener("devicechange", onChange);
}

export async function chooseCamera(video: HTMLVideoElement, deviceId: string) {
  localStorage.setItem(STORAGE_KEY, deviceId);
  await startCamera(video, deviceId);
}

export function capture(video: HTMLVideoElement) {
  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext("2d")!.drawImage(video, 0, 0);
  return canvas.toDataURL("image/jpeg", 0.92);
}

export function fileToDataURL(file: File) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

export const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
