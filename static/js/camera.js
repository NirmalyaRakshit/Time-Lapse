/**
 * Webcam capture helper using navigator.mediaDevices.getUserMedia.
 *
 * Usage:
 *   CameraCapture.open().then(dataUrl => ...).catch(err => ...)
 */
(function () {
  "use strict";

  const modal = document.getElementById("camera-modal");
  const video = document.getElementById("camera-video");
  const canvas = document.getElementById("camera-canvas");
  const preview = document.getElementById("camera-preview");
  const errorEl = document.getElementById("camera-error");
  const btnCapture = document.getElementById("btn-capture");
  const btnRetake = document.getElementById("btn-retake");
  const btnConfirm = document.getElementById("btn-confirm");
  const titleEl = document.getElementById("camera-title");
  const subtitleEl = document.getElementById("camera-subtitle");

  let stream = null;
  let capturedDataUrl = null;
  let resolver = null;
  let rejecter = null;

  function showError(message) {
    if (!errorEl) return;
    errorEl.hidden = !message;
    errorEl.textContent = message || "";
  }

  function setCapturedState(hasPhoto) {
    if (!video || !preview) return;
    video.hidden = hasPhoto;
    preview.hidden = !hasPhoto;
    btnCapture.hidden = hasPhoto;
    btnRetake.hidden = !hasPhoto;
    btnConfirm.hidden = !hasPhoto;
  }

  async function startCamera() {
    stopCamera();
    showError("");
    capturedDataUrl = null;
    setCapturedState(false);

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error("Camera is not supported in this browser.");
    }

    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      video.srcObject = stream;
      await video.play();
    } catch (err) {
      const msg =
        err && err.name === "NotAllowedError"
          ? "Camera permission denied. Allow camera access and try again."
          : "Camera unavailable. Check that a webcam is connected and not in use.";
      throw new Error(msg);
    }
  }

  function stopCamera() {
    if (stream) {
      stream.getTracks().forEach(function (track) {
        track.stop();
      });
      stream = null;
    }
    if (video) {
      video.srcObject = null;
    }
  }

  function captureFrame() {
    if (!video || !canvas) return null;
    const width = video.videoWidth || 640;
    const height = video.videoHeight || 480;
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(video, 0, 0, width, height);
    // Prefer JPEG for smaller files
    return canvas.toDataURL("image/jpeg", 0.92);
  }

  function closeAndReject(reason) {
    stopCamera();
    if (modal) modal.hidden = true;
    if (rejecter) {
      const rej = rejecter;
      resolver = null;
      rejecter = null;
      rej(reason || new Error("Camera closed."));
    }
  }

  function closeAndResolve(dataUrl) {
    stopCamera();
    if (modal) modal.hidden = true;
    if (resolver) {
      const res = resolver;
      resolver = null;
      rejecter = null;
      res(dataUrl);
    }
  }

  if (btnCapture) {
    btnCapture.addEventListener("click", function () {
      capturedDataUrl = captureFrame();
      if (!capturedDataUrl) {
        showError("Could not capture photo. Try again.");
        return;
      }
      preview.src = capturedDataUrl;
      setCapturedState(true);
    });
  }

  if (btnRetake) {
    btnRetake.addEventListener("click", function () {
      capturedDataUrl = null;
      preview.removeAttribute("src");
      setCapturedState(false);
      showError("");
    });
  }

  if (btnConfirm) {
    btnConfirm.addEventListener("click", function () {
      if (!capturedDataUrl) {
        showError("Please capture a photo first.");
        return;
      }
      closeAndResolve(capturedDataUrl);
    });
  }

  // Closing modal cancels the pending promise
  if (modal) {
    modal.addEventListener("click", function (event) {
      if (event.target.matches("[data-close-modal]") || event.target.classList.contains("modal-backdrop")) {
        closeAndReject(new Error("Photo capture cancelled."));
      }
    });
  }

  window.CameraCapture = {
    /**
     * Open camera UI and resolve with a data URL when confirmed.
     */
    open: function (options) {
      options = options || {};
      if (titleEl && options.title) titleEl.textContent = options.title;
      if (subtitleEl && options.subtitle) subtitleEl.textContent = options.subtitle;

      return new Promise(function (resolve, reject) {
        resolver = resolve;
        rejecter = reject;
        if (modal) modal.hidden = false;
        startCamera().catch(function (err) {
          showError(err.message || String(err));
          // Keep modal open so user can close it after reading the error
        });
      });
    },
    cancel: function () {
      closeAndReject(new Error("Photo capture cancelled."));
    },
  };
})();
