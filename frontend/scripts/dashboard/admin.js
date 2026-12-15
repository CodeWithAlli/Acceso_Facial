// frontend/scripts/dashboard/admin.js
// Acciones que requieren sesion de administrador (token guardado en
// localStorage por login.html). Si no hay sesion, se avisa y se manda
// a login.html en vez de dejar que el fetch falle en silencio.
//
// Toda accion que cambia datos sensibles (sueldo, horas extra, horario,
// editar/eliminar una marcacion, justificar, registrar una excepcion)
// pasa primero por confirmarConAvisoLegal() (ver scripts/core/legal.js)
// antes de llamar a la API.

(function exigirSesionAdmin() {
  const token  = localStorage.getItem('admin_token');
  const nombre = localStorage.getItem('admin_nombre');
  if (!token) {
    window.location.href = 'login.html';
    return;
  }
  document.getElementById('admin-estado').textContent = `Sesión activa: ${nombre}`;
})();

function cerrarSesionAdmin() {
  localStorage.removeItem('admin_token');
  localStorage.removeItem('admin_nombre');
  window.location.href = 'login.html';
}

function tokenAdminOrRedirigir() {
  const token = localStorage.getItem('admin_token');
  if (!token) {
    alert('Necesitas iniciar sesion como administrador para esta accion');
    window.location.href = 'login.html';
    return null;
  }
  return token;
}

async function asignarSalario() {
  if (!personaActual) return;

  const monto    = parseFloat(document.getElementById('salario-monto').value);
  const periodo  = document.getElementById('salario-periodo').value;
  const div      = document.getElementById('salario-resultado');

  if (isNaN(monto) || monto < 0) { div.textContent = '❌ Ingresa un sueldo válido'; return; }

  confirmarConAvisoLegal(
    `Asignar a ${personaActual.nombre_completo} un sueldo de S/. ${monto.toFixed(2)} (${periodo}).`,
    async () => {
      const token = tokenAdminOrRedirigir();
      if (!token) return;

      const res = await fetch(`${API}/usuarios/${personaActual.id}/salario`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
        body: JSON.stringify({ salario_mensual: monto, periodo_pago: periodo })
      });
      const data = await res.json();
      div.textContent = res.ok ? `✅ ${data.mensaje}` : `❌ ${data.error || 'No se pudo guardar el sueldo'}`;
      if (res.ok) personaActual.salario_mensual = monto, personaActual.periodo_pago = periodo;
    }
  );
}

async function calcularResumen() {
  if (!personaActual) return;

  const mes      = document.getElementById('resumen-periodo').value;   // 'YYYY-MM'
  const quincena = document.getElementById('resumen-quincena').value;  // '' | 'Q1' | 'Q2'
  if (!mes) { mostrarResultado('Selecciona un mes', false); return; }

  const periodo = quincena ? `${mes}-${quincena}` : mes;

  confirmarConAvisoLegal(
    `Calcular el resumen de pago de ${personaActual.nombre_completo} para ${periodo}.`,
    async () => {
      const token = tokenAdminOrRedirigir();
      if (!token) return;

      const res = await fetch(`${API}/resumen`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
        body: JSON.stringify({ usuario_id: personaActual.id, periodo })
      });
      const data = await res.json();

      const panel = document.getElementById('resumen-panel');
      const badge = document.getElementById('resumen-badge');
      const cards = document.getElementById('resumen-cards');

      if (!res.ok) {
        panel.classList.add('oculto');
        mostrarResultado(data.msg || data.error || 'Error al calcular el resumen', false);
        return;
      }

      panel.classList.remove('oculto');

      let cardsHtml = `
        <div class='card'><div class='numero'>${data.dias_habiles}</div><div class='label'>Días hábiles</div></div>
        <div class='card'><div class='numero'>${data.dias_asistidos}</div><div class='label'>Asistidos</div></div>
        <div class='card'><div class='numero'>${data.dias_excepcion}</div><div class='label'>Vacaciones / descanso médico</div></div>
        <div class='card'><div class='numero'>${data.faltas}</div><div class='label'>Faltas</div></div>
        <div class='card'><div class='numero'>${data.faltas_justificadas}</div><div class='label'>Justificadas</div></div>
        <div class='card'><div class='numero'>${data.tardanzas}</div><div class='label'>Tardanzas</div></div>
        <div class='card'><div class='numero'>S/. ${data.descuento_calculado}</div><div class='label'>Descuento por faltas</div></div>
      `;

      if (data.horas_extra_activas) {
        cardsHtml += `
          <div class='card'><div class='numero'>${data.horas_extra_25 + data.horas_extra_35}h</div><div class='label'>Horas extra (${data.horas_extra_25}h al 25% + ${data.horas_extra_35}h al 35%)</div></div>
          <div class='card'><div class='numero'>S/. ${data.monto_horas_extra}</div><div class='label'>Pago por horas extra</div></div>
        `;
      }

      cardsHtml += `<div class='card'><div class='numero'>S/. ${data.pago_estimado}</div><div class='label'>Pago estimado del periodo</div></div>`;

      if (!data.salario_mensual) {
        badge.className   = 'badge-estado riesgo';
        badge.textContent = '⚠️ Esta persona todavía no tiene un sueldo asignado — el pago estimado será S/. 0';
      } else if (data.descuento_calculado > 0) {
        badge.className   = 'badge-estado mal';
        badge.textContent = `⚠️ Se aplica un descuento de S/. ${data.descuento_calculado} por ${data.faltas_con_descuento} falta(s) sin justificar`;
      } else {
        badge.className   = 'badge-estado ok';
        badge.textContent = '✅ Sin descuentos este periodo';
      }

      cards.innerHTML = cardsHtml;
      if (typeof cargarGraficoFaltas === 'function') cargarGraficoFaltas(data);
    }
  );
}

async function guardarJustificacion() {
  if (!personaActual) return;

  const fecha  = document.getElementById('justificacion-fecha').value;
  const tipo   = document.getElementById('justificacion-tipo').value;
  const motivo = document.getElementById('justificacion-motivo').value.trim();
  if (!fecha || !motivo) { mostrarResultado('Completa fecha y motivo', false); return; }

  confirmarConAvisoLegal(
    `Justificar "${tipo}" para ${personaActual.nombre_completo} el ${fecha}.`,
    async () => {
      const token = tokenAdminOrRedirigir();
      if (!token) return;

      const res = await fetch(`${API}/justificaciones`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
        body: JSON.stringify({ usuario_id: personaActual.id, fecha, tipo, motivo })
      });
      const data = await res.json();
      const div = document.getElementById('justificacion-resultado');
      div.textContent = res.ok ? `✅ ${data.mensaje}` : `❌ ${data.error || data.msg}`;
    }
  );
}

async function guardarExcepcion() {
  if (!personaActual) return;

  const tipo         = document.getElementById('excepcion-tipo').value;
  const fecha_inicio = document.getElementById('excepcion-inicio').value;
  const fecha_fin    = document.getElementById('excepcion-fin').value;
  const motivo       = document.getElementById('excepcion-motivo').value.trim();
  const div = document.getElementById('excepcion-resultado');

  if (!fecha_inicio || !fecha_fin) { div.textContent = '❌ Completa la fecha de inicio y fin'; return; }
  if (fecha_fin < fecha_inicio) { div.textContent = '❌ La fecha fin no puede ser anterior a la de inicio'; return; }

  confirmarConAvisoLegal(
    `Registrar "${tipo}" para ${personaActual.nombre_completo} del ${fecha_inicio} al ${fecha_fin}.`,
    async () => {
      const token = tokenAdminOrRedirigir();
      if (!token) return;

      const res = await fetch(`${API}/excepciones`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
        body: JSON.stringify({ usuario_id: personaActual.id, tipo, fecha_inicio, fecha_fin, motivo })
      });
      const data = await res.json();

      if (!res.ok) {
        div.textContent = `❌ ${data.error || 'No se pudo guardar la excepción'}`;
        return;
      }

      let mensaje = `✅ ${data.mensaje}`;
      if (tipo === 'descanso_medico') {
        mensaje += ` — ${data.dias_tramo_empleador} día(s) dentro del tope de la empresa`;
        if (data.dias_tramo_essalud > 0) {
          mensaje += `, ${data.dias_tramo_essalud} día(s) van a reembolso EsSalud (CITT)`;
        }
      }
      div.textContent = mensaje;
      if (data.aviso_essalud) div.textContent += `. ⚠️ ${data.aviso_essalud}`;
    }
  );
}

async function editarRegistro(acceso_id) {
  const nuevaHora = prompt(
    'Nueva fecha y hora del registro (formato: AAAA-MM-DD HH:MM), ejemplo: 2026-07-07 08:15'
  );
  if (!nuevaHora) return;

  confirmarConAvisoLegal(
    `Cambiar manualmente la hora de este registro a ${nuevaHora}.`,
    async () => {
      const token = tokenAdminOrRedirigir();
      if (!token) return;

      const res = await fetch(`${API}/accesos/${acceso_id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
        body: JSON.stringify({ hora: nuevaHora })
      });
      const data = await res.json();

      if (res.ok) {
        mostrarResultado('✅ Registro actualizado', true);
        cargarHistorial(personaActual.id);
        cargarGrafico(personaActual.id);
      } else {
        mostrarResultado(`❌ ${data.error || 'No se pudo editar el registro'}`, false);
      }
    }
  );
}

async function eliminarRegistro(acceso_id) {
  confirmarConAvisoLegal(
    'Eliminar esta marcación (no se puede deshacer). A continuación se te pedirá una foto para confirmar tu identidad.',
    async () => {
      const token = tokenAdminOrRedirigir();
      if (!token) return;

      let imagen_base64;
      try {
        imagen_base64 = await capturarFotoRapida();
      } catch (e) {
        mostrarResultado('❌ No se pudo acceder a la cámara para confirmar tu rostro', false);
        return;
      }

      const res = await fetch(`${API}/accesos/${acceso_id}`, {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
        body: JSON.stringify({ imagen_base64 })
      });
      const data = await res.json();

      if (res.ok) {
        mostrarResultado('✅ Marcación eliminada', true);
        cargarHistorial(personaActual.id);
        cargarGrafico(personaActual.id);
      } else {
        mostrarResultado(`❌ ${data.error || 'No se pudo eliminar el registro'}`, false);
      }
    }
  );
}
