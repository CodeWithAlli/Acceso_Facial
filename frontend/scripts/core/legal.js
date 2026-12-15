// frontend/scripts/core/legal.js
// Aviso legal reutilizable antes de cualquier accion sensible del admin:
// asignar sueldo, activar horas extra, cambiar el horario de la empresa,
// editar o eliminar una marcacion. No reemplaza la re-verificacion facial
// que ya existe para eliminar (eliminarRegistro) -- esto es ademas, no
// en vez de.
//
// Requiere que el HTML tenga el overlay #overlay-legal (ver dashboard.html).

function confirmarConAvisoLegal(mensajeAccion, onConfirmar) {
  const overlay = document.getElementById('overlay-legal');
  const textoAccion = document.getElementById('toast-legal-accion');
  const btnConfirmar = document.getElementById('toast-legal-confirmar');
  const btnCancelar  = document.getElementById('toast-legal-cancelar');

  textoAccion.textContent = mensajeAccion;
  overlay.classList.remove('oculto');

  // Se reasignan los handlers cada vez (en vez de dejarlos acumular) para
  // que el "Confirmar" siempre ejecute SOLO la accion actual.
  const limpiar = () => {
    overlay.classList.add('oculto');
    btnConfirmar.onclick = null;
    btnCancelar.onclick  = null;
  };

  btnConfirmar.onclick = () => { limpiar(); onConfirmar(); };
  btnCancelar.onclick  = () => { limpiar(); };
}
