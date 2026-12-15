// frontend/scripts/dashboard/papelera.js
// Vista de solo lectura de las marcaciones eliminadas (borrado logico).
// Igual para cualquier administrador -- no se filtra por quien tiene la
// sesion abierta. No hay botones de editar/restaurar aqui a proposito:
// es un registro de auditoria, no una pantalla de trabajo.
//
// Vive aparte del panel de la persona buscada para no mezclar ambas
// vistas: se abre desde el link "Papelera" del menu, y al abrirla se
// oculta el panel de la persona (y viceversa, ver seleccionarPersona en
// search.js).

function togglePapelera() {
  const panelPapelera = document.getElementById('panel-papelera');
  const panelPersona  = document.getElementById('panel-persona');
  const panelConfig   = document.getElementById('panel-configuracion');
  const fichaBuscar   = document.getElementById('ficha-buscar');
  const seVaAMostrar  = panelPapelera.classList.contains('oculto');

  panelPapelera.classList.toggle('oculto', !seVaAMostrar);
  fichaBuscar.classList.toggle('oculto', seVaAMostrar);
  if (seVaAMostrar) {
    panelPersona.classList.add('oculto');
    panelConfig.classList.add('oculto');
    cargarPapelera();
  }
}

async function cargarPapelera() {
  const token = localStorage.getItem('admin_token');
  if (!token) {
    mostrarResultado('❌ Debes iniciar sesión como administrador', false);
    return;
  }

  const { ok, data } = await fetchJSON(`${API}/accesos/eliminados?limite=100`, {
    headers: { 'Authorization': `Bearer ${token}` }
  });
  if (!ok) {
    mostrarResultado('❌ No se pudo cargar la papelera', false);
    return;
  }

  const tbody = document.getElementById('tabla-papelera');

  if (data.length === 0) {
    tbody.innerHTML = `<tr><td colspan='5' style='text-align:center;color:var(--color-ink-soft)'>Sin marcaciones eliminadas</td></tr>`;
    return;
  }

  tbody.innerHTML = data.map(row => `
    <tr>
      <td>${row.nombre_completo} <span style='color:var(--color-ink-soft)'>(${row.dni})</span></td>
      <td><span class='badge-${row.tipo_evento}'>${row.tipo_evento.toUpperCase()}</span></td>
      <td>${row.fecha} — ${new Date(row.hora).toLocaleTimeString()}</td>
      <td>${row.eliminado_por_nombre || '—'}</td>
      <td>${new Date(row.eliminado_en).toLocaleString()}</td>
    </tr>
  `).join('');
}
