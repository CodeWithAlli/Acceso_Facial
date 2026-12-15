// frontend/scripts/dashboard/configuracion.js
// Panel de configuracion global del sistema: horario esperado y si la
// empresa reconoce horas extra. Afecta a TODOS los trabajadores, por eso
// pide confirmacion con el aviso legal antes de guardar.

function toggleConfiguracion() {
  const panelConfig  = document.getElementById('panel-configuracion');
  const panelPersona = document.getElementById('panel-persona');
  const panelPapelera = document.getElementById('panel-papelera');
  const fichaBuscar   = document.getElementById('ficha-buscar');
  const seVaAMostrar  = panelConfig.classList.contains('oculto');

  panelConfig.classList.toggle('oculto', !seVaAMostrar);
  fichaBuscar.classList.toggle('oculto', seVaAMostrar);
  if (seVaAMostrar) {
    panelPersona.classList.add('oculto');
    panelPapelera.classList.add('oculto');
    cargarConfiguracion();
  }
}

async function cargarConfiguracion() {
  const token = tokenAdminOrRedirigir();
  if (!token) return;

  const { ok, data } = await fetchJSON(`${API}/configuracion`, {
    headers: { 'Authorization': `Bearer ${token}` }
  });
  if (!ok) {
    document.getElementById('configuracion-resultado').textContent = '❌ No se pudo cargar la configuración';
    return;
  }

  document.getElementById('config-hora-entrada').value = data.hora_entrada_esperada;
  document.getElementById('config-hora-salida').value  = data.hora_salida_esperada;
  document.getElementById('config-tolerancia').value   = data.tolerancia_minutos;
  document.getElementById('config-horas-extras').checked = data.permite_horas_extras;
}

function guardarConfiguracion() {
  const horaEntrada = document.getElementById('config-hora-entrada').value;
  const horaSalida  = document.getElementById('config-hora-salida').value;
  const tolerancia  = parseInt(document.getElementById('config-tolerancia').value) || 0;
  const horasExtras = document.getElementById('config-horas-extras').checked;
  const div = document.getElementById('configuracion-resultado');

  if (!horaEntrada || !horaSalida) {
    div.textContent = '❌ Completa la hora de entrada y de salida';
    return;
  }

  const mensaje = horasExtras
    ? `Cambiar el horario a ${horaEntrada}–${horaSalida} y ACTIVAR el pago de horas extra para toda la empresa.`
    : `Cambiar el horario a ${horaEntrada}–${horaSalida} y mantener desactivado el pago de horas extra.`;

  confirmarConAvisoLegal(mensaje, async () => {
    const token = tokenAdminOrRedirigir();
    if (!token) return;

    const res = await fetch(`${API}/configuracion`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
      body: JSON.stringify({
        hora_entrada_esperada: horaEntrada,
        hora_salida_esperada: horaSalida,
        tolerancia_minutos: tolerancia,
        permite_horas_extras: horasExtras
      })
    });
    const data = await res.json();
    div.textContent = res.ok ? `✅ ${data.mensaje}` : `❌ ${data.error || 'No se pudo guardar'}`;
  });
}
