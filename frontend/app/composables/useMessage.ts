export function useMessage(initial = "") {
  const text = ref(initial);
  const error = ref(false);
  const show = (value: string, isError = false) => {
    text.value = value;
    error.value = isError;
  };
  return { text, error, show };
}
