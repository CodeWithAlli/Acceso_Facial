// frontend/scripts/core/utils.js
// Funciones comunes compartidas por todos los módulos

/**
 * Muestra una notificación tipo Toast en la pantalla
 * @param {string} mensaje - Texto a mostrar
 * @param {string} tipo - 'exito', 'error', 'advertencia' o 'info'
 * @param {number} duracion - Tiempo en ms (default: 4000)
 */
function mostrarToast(mensaje, tipo = 'info', duracion = 4000) {
  let container = document.getElementById('toast-container');
  
  // Si no existe el contenedor flotante en la página, lo crea
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    document.body.appendChild(container);
  }

  const toast = document.createElement('div');
  toast.className = `toast ${tipo}`;
  toast.innerHTML = `<span>${mensaje}</span>`;

  container.appendChild(toast);

  // Ocultar y remover el toast automáticamente
  setTimeout(() => {
    toast.style.animation = 'fadeOut 0.3s ease-in forwards';
    toast.addEventListener('animationend', () => {
      toast.remove();
    });
  }, duracion);
}

/**
 * Muestra el resultado de una acción. 
 * Mantiene compatibilidad actualizando el div #resultado y lanzando un Toast.
 */
function mostrarResultado(mensaje, exito) {
  // 1. Compatibilidad con tu div #resultado
  const div = document.getElementById('resultado');
  if (div) {
    div.textContent = mensaje;
    div.className   = 'resultado ' + (exito ? 'exito' : 'error');
    setTimeout(() => { div.className = 'resultado oculto'; }, 4000);
  }

  // 2. Notificación flotante Toast
  const tipoToast = exito ? 'exito' : 'error';
  mostrarToast(mensaje, tipoToast);
}

// La funcion reproducirAudio() vivia duplicada aqui Y en voice.js, cada
// una con una URL distinta (una hardcodeada a localhost, sin soporte para
// produccion). Ahora existe una sola version, en voice.js, cargada donde
// se necesita reproducir audio (index.html).

async function fetchJSON(url, opciones = {}) {
  const res  = await fetch(url, opciones);
  const data = await res.json();
  return { ok: res.ok, data };
}

/**
 * Prende la camara, espera un instante para que el video se estabilice,
 * toma UNA foto, apaga la camara, y retorna la imagen en base64.
 * Pensada para confirmaciones puntuales (ej. re-verificar el rostro del
 * admin antes de una accion destructiva) donde no hay un <video> visible
 * permanente en la pagina, como en index.html.
 * Lanza un Error si el usuario no da permiso de camara o no hay camara.
 */
async function capturarFotoRapida() {
  const stream = await navigator.mediaDevices.getUserMedia({ video: true });
  const video = document.createElement('video');
  video.srcObject = stream;
  video.playsInline = true;
  await video.play();

  // Un pequeno respiro para que la camara ajuste exposicion/enfoque
  await new Promise(resolve => setTimeout(resolve, 600));

  const canvas = document.createElement('canvas');
  canvas.width  = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext('2d').drawImage(video, 0, 0);

  stream.getTracks().forEach(track => track.stop());

  return canvas.toDataURL('image/jpeg', 0.9);
}