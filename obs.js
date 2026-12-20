export function obsMessage(socket, op, requestId) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => finish(Error("OBS request timed out.")), 5000);
    function finish(error, data) {
      clearTimeout(timer);
      socket.removeEventListener("message", receive);
      socket.removeEventListener("close", closed);
      error ? reject(error) : resolve(data);
    }
    function closed(event) {
      finish(Error(`OBS disconnected (WebSocket code ${event.code}). Check its address and password.`));
    }
    function receive(event) {
      const message = JSON.parse(event.data);
      if (message.op === op && (!requestId || message.d.requestId === requestId)) finish(null, message.d);
    }
    socket.addEventListener("message", receive);
    socket.addEventListener("close", closed);
  });
}
export async function digest(text) {
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return btoa(String.fromCharCode(...new Uint8Array(hash)));
}
export async function obsFrame(socket, sourceName, native = false, jpegWidth = 0) {
  const requestId = crypto.randomUUID();
  const reply = obsMessage(socket, 7, requestId);
  socket.send(JSON.stringify({op: 6, d: {requestId, requestType: "GetSourceScreenshot",
    requestData: jpegWidth
      ? {sourceName, imageFormat: "jpg", imageWidth: jpegWidth, imageCompressionQuality: jpegWidth === 1280 ? 90 : 95}
      : {sourceName, imageFormat: "png", ...(native ? {} : {imageWidth: 1600})}}}));
  const result = await reply;
  if (!result.requestStatus.result) {
    const {code, comment} = result.requestStatus;
    throw Error(`OBS frame request failed (${code}). ${comment || "Check the capture source."}`);
  }
  const image = new Image();
  image.src = result.responseData.imageData;
  await image.decode();
  return image;
}
