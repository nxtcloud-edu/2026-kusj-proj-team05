export function useCamera() {
  const video = ref<HTMLVideoElement | null>(null);
  const cameras = ref<Camera[]>([]);
  const cameraId = ref("");
  const live = ref(false);
  let detach = () => {};

  async function start() {
    detach = await setupCamera(video.value!, (list, current) => {
      cameras.value = list;
      cameraId.value = current;
    });
    live.value = true;
  }

  async function choose() {
    await chooseCamera(video.value!, cameraId.value);
  }

  onBeforeUnmount(() => {
    detach();
    if (video.value) stopCamera(video.value);
  });

  return { video, cameras, cameraId, live, start, choose };
}
