from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/legal", tags=["legal"])

DISCLAIMER = (
    "MODELO ORIENTATIVO - LibreInmuebles. Este documento es una plantilla de caracter "
    "general e informativo; NO constituye asesoramiento juridico y no reemplaza la revision "
    "profesional. Antes de firmar, verificá la normativa vigente y consultá con un abogado o "
    "escribano de confianza (Paso de los Libres, Corrientes)."
)


def _contract_alquiler_vivienda() -> str:
    return """
<p><strong>PARTES:</strong> [APELLIDO Y NOMBRE DEL LOCADOR], DNI [DOCUMENTO], con domicilio
en [DOMICILIO DEL LOCADOR], en adelante el LOCADOR; y [APELLIDO Y NOMBRE DEL LOCATARIO], DNI
[DOCUMENTO], con domicilio en [DOMICILIO DEL LOCATARIO], en adelante el LOCATARIO, convienen
celebrar el presente contrato de locacion de inmueble destinado a vivienda, sujeto a las
siguientes clausulas:</p>

<p><strong>PRIMERA - OBJETO Y UBICACION:</strong> El LOCADOR da en locacion al LOCATARIO el inmueble
ubicado en [DIRECCION COMPLETA], localidad de Paso de los Libres, Corrientes, conforme el plano,
fotografias y anexos que las partes declaran conocer y aceptar.</p>

<p><strong>SEGUNDA - DESTINO:</strong> El inmueble se destinara exclusivamente a [vivienda familiar /
vivienda / otro destino licito pactado], quien no podra darle otro uso, sublocarlo ni cederlo total
o parcialmente sin autorizacion escrita del LOCADOR.</p>

<p><strong>TERCERA - PLAZO:</strong> El plazo de locacion es de [CANTIDAD] [MESES/ANOS], contados desde
[FECHA DE INICIO], venciendo el [FECHA DE FIN]. Las partes pueden pactar la renovacion o prorroga en
las condiciones que acuerden.</p>

<p><strong>CUARTA - PRECIO Y FORMA DE PAGO:</strong> El canon mensual sera de [MONEDA] [MONTO] (en letras:
[MONTO EN LETRAS]), pagadero por mes [anticipado/vencido] dentro de los primeros [X] dias de cada mes,
por [medio de pago]. Los gastos y comisiones bancarias, si los hubiera, seran a cargo de [parte].</p>

<p><strong>QUINTA - ACTUALIZACION (si se pacta):</strong> [OPCIONAL] Las partes acuerdan ajustar el precio
cada [CANTIDAD] meses, aplicando [indice/metodo acordado, por ej. IPC/ICL/otro indicador o porcentaje],
sobre el valor vigente al momento del ajuste. Si no se pacta actualizacion, se dejara constancia expresa.</p>

<p><strong>SEXTA - GARANTIA Y DEPOSITO:</strong> El LOCATARIO entrega en concepto de [deposito en garantia /
garantia / fiador / otra garantia] la suma de [MONTO/DETALLE], que se devolvera al finalizar el contrato,
una vez verificado el buen estado del inmueble y el pago de las obligaciones pendientes. Condiciones:
[detalle].</p>

<p><strong>SEPTIMA - EXPENSAS Y SERVICIOS:</strong> Estaran a cargo del LOCATARIO los servicios de [luz /
agua / gas / internet / etc.] y las expensas [ordinarias / las que pacten]. Las expensas extraordinarias
o cargas estructurales estaran a cargo del LOCADOR, salvo pacto en contrario permitido por ley.</p>

<p><strong>OCTAVA - ESTADO Y CONSERVACION:</strong> El LOCATARIO recibe el inmueble en el estado que surge
del inventario/fotos anexas y se obliga a conservarlo. Las reparaciones por desgaste propio del uso y el
mantenimiento estructural corresponden al LOCADOR; los danos por culpa o mal uso del LOCATARIO seran por
su cuenta.</p>

<p><strong>NOVENA - MEJORAS:</strong> El LOCATARIO no podra realizar mejoras ni modificaciones sin
autorizacion escrita del LOCADOR. El régimen de mejoras y su reembolso quedara sujeto a lo pactado y a
la normativa aplicable.</p>

<p><strong>DECIMA - RESCISION ANTICIPADA:</strong> Si alguna de las partes desea rescindir antes del
vencimiento, debera notificar a la otra con [X] dias/meses de anticipacion. Indemnizaciones, penalidades
o condiciones de salida anticipada: [pactar segun corresponda y normativa vigente].</p>

<p><strong>DECIMO PRIMERA - RESTITUCION:</strong> Al finalizar o resolverse el contrato, el LOCATARIO
restituira el inmueble libre de ocupantes, en el estado pactado y con los servicios y tasas al dia.</p>

<p><strong>DECIMO SEGUNDA - DOMICILIOS Y JURISDICCION:</strong> Las partes constituyen domicilios
especiales en los indicados y se someten a los Tribunales Ordinarios de Paso de los Libres,
provincia de Corrientes, salvo pacto valido en contrario.</p>

<p>En [CIUDAD], a [FECHA].<br><br>
___________________________ &nbsp;&nbsp;&nbsp; ___________________________<br>
Firma del LOCADOR &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; Firma del LOCATARIO</p>
"""


def _contract_alquiler_temporal() -> str:
    return """
<p><strong>PARTES:</strong> [APELLIDO Y NOMBRE DEL LOCADOR], DNI [DOCUMENTO], en adelante el
LOCADOR; y [APELLIDO Y NOMBRE DEL LOCATARIO], DNI [DOCUMENTO], en adelante el LOCATARIO, convienen
la locacion temporal del inmueble ubicado en [DIRECCION], Paso de los Libres, Corrientes, con
destino exclusivamente [turistico / transitorio / descanso], conforme las siguientes clausulas:</p>

<p><strong>PRIMERA - OBJETO Y OCUPACION:</strong> El LOCADOR cede el uso y goce del inmueble al
LOCATARIO y acompanantes detallados, por el periodo comprendido entre [FECHA DE INGRESO] y
[FECHA DE EGRESO] (total: [N] dias/noches, [N] personas maximo).</p>

<p><strong>SEGUNDA - PRECIO:</strong> El valor total acordado es de [MONEDA] [MONTO], abonado de la
siguiente forma: [SENA/RESERVA] en concepto de reserva y el saldo [al ingresar / antes del ingreso].
La reserva pierde valor si el LOCATARIO no se presenta, salvo fuerza mayor debidamente acreditada o
lo que pacten las partes.</p>

<p><strong>TERCERA - SERVICIOS:</strong> Los servicios [agua, luz, gas, wifi, etc.] estan [incluidos /
no incluidos] en el precio. El consumo excesivo o danios podran ser facturados al LOCATARIO.</p>

<p><strong>CUARTA - CONVIVENCIA Y USO:</strong> El LOCATARIO respetara el reglamento interno, el
descanso de los vecinos y las normas municipales. Queda prohibido [fiestas / mascotas / fumar / etc.,
segun corresponda] salvo autorizacion expresa.</p>

<p><strong>QUINTA - DEPOSITO Y GARANTIA:</strong> Se constituye un deposito de [MONEDA] [MONTO]
por eventuales danos, reintegrable dentro de los [N] dias posteriores al egreso si el inmueble fue
entregado en el mismo estado y sin deudas.</p>

<p><strong>SEXTA - RESPONSABILIDAD:</strong> El LOCATARIO responde por los danos causados por el o sus
acompanantes. Se recomienda contar con seguro de responsabilidad civil durante la estadia.</p>

<p><strong>SEPTIMA - CHECK-IN Y CHECK-OUT:</strong> El ingreso se efectua a las [HORA] y el egreso el
dia de partida a las [HORA]. La entrega de llaves se documentara por mensaje o acta simple.</p>

<p>En [CIUDAD], a [FECHA].<br><br>
___________________________ &nbsp;&nbsp;&nbsp; ___________________________<br>
Firma del LOCADOR &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; Firma del LOCATARIO</p>
"""


def _contract_compraventa() -> str:
    return """
<p><strong>COMPROMISO DE COMPRAVENTA / BOLETO:</strong> Entre [APELLIDO Y NOMBRE DEL VENDEDOR], DNI
[DOCUMENTO], en adelante el VENDEDOR; y [APELLIDO Y NOMBRE DEL COMPRADOR], DNI [DOCUMENTO], en
adelante el COMPRADOR, se conviene lo siguiente:</p>

<p><strong>PRIMERA - OBJETO:</strong> El VENDEDOR se obliga a vender y el COMPRADOR a comprar el
inmueble ubicado en [DIRECCION COMPLETA], Paso de los Libres, Corrientes, individualizado segun
[PARTIDA/MATRICULA/PLANO], en el estado que declara conocer.</p>

<p><strong>SEGUNDA - PRECIO Y FORMA DE PAGO:</strong> El precio total es de [MONEDA] [MONTO].
Forma de pago: [SENA] en este acto, [PAGOS PARCIALES] y el saldo al momento de la escrituracion
traslativa de dominio contra entrega del inmueble.</p>

<p><strong>TERCERA - TITULO Y ESTADO:</strong> El VENDEDOR declara ser legitimo propietario y que el
inmueble se encuentra [libre de ocupantes / condiciones]. Antes de la escritura, el COMPRADOR debera
verificar informes de dominio, inhibiciones y deudas (municipales, rentas, servicios). La escritura se
otorgara en el plazo de [N] dias habiles desde el cumplimiento de las condiciones pactadas.</p>

<p><strong>CUARTA - GASTOS E IMPUESTOS:</strong> Los tributos, sellados, honorarios y gastos de
escrituracion se distribuiran asi: [DISTRIBUCION], conforme acuerdo de partes y normativa aplicable.</p>

<p><strong>QUINTA - SENA:</strong> La suma entregada en concepto de sena se regira por lo pactado por las
partes y la normativa aplicable (arts. 1059 y cctes. del Codigo Civil y Comercial, segun corresponda).</p>

<p><strong>SEXTA - POSESION:</strong> La entrega de la posesion se producira [en la firma de la escritura /
en la fecha pactada]. Hasta entonces el VENDEDOR conserva la responsabilidad sobre el inmueble.</p>

<p><strong>SEPTIMA - INCUMPLIMIENTO:</strong> Ante mora de una de las partes por mas de [N] dias, la otra
podra intimar fehacientemente y resolver o exigir cumplimiento, conforme a lo pactado y a derecho.</p>

<p><strong>OCTAVA - JURISDICCION:</strong> Las partes se someten a los Tribunales Ordinarios de
Paso de los Libres, Corrientes, constituyendo domicilios especiales en los indicados.</p>

<p>En [CIUDAD], a [FECHA].<br><br>
___________________________ &nbsp;&nbsp;&nbsp; ___________________________<br>
Firma del VENDEDOR &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; Firma del COMPRADOR</p>
"""


def _recibo_sena() -> str:
    return """
<p><strong>RECIBO DE SENA / RESERVA:</strong> En la ciudad de Paso de los Libres, Corrientes, a los
[FECHA], yo [APELLIDO Y NOMBRE DEL RECEPTOR], DNI [DOCUMENTO], declaro haber recibido de
[APELLIDO Y NOMBRE DEL ENTREGANTE], DNI [DOCUMENTO], la suma de [MONEDA] [MONTO] (en letras:
[MONTO EN LETRAS]) en concepto de sena/reserva vinculada al inmueble sito en [DIRECCION].</p>

<p><strong>1. OPERACION:</strong> La sena se entrega por la [reserva / futura locacion / futura compra]
del inmueble mencionado, cuyo precio/ canon tentativo es [MONTO TOTAL] y cuyas condiciones principales
son: [condiciones].</p>

<p><strong>2. PLAZO:</strong> Las partes se comprometen a suscribir el contrato definitivo antes del
[FECHA LIMITE]. Si no se firma por causa imputable a [parte], se aplicara lo siguiente: [consecuencia
pactada].</p>

<p><strong>3. FORMA DE PAGO DE LA SENA:</strong> [efectivo / transferencia / otro] - comprobante/ref:
[NUMERO].</p>

<p><strong>4. ACLARACION:</strong> Este recibo deja constancia de la reserva y no reemplaza el contrato
definitivo. Se recomienda verificar titularidad, deudas y estado del inmueble antes de avanzar.</p>

<p><br>___________________________ &nbsp;&nbsp;&nbsp; ___________________________<br>
Firma de quien recibe &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; Firma de quien entrega</p>
"""


def _recibo_pago_alquiler() -> str:
    return """
<p><strong>RECIBO DE PAGO DE ALQUILER:</strong> En [CIUDAD], a los [FECHA], yo [APELLIDO Y NOMBRE DEL
LOCADOR/ADMINISTRADOR], DNI/CUIT [DOCUMENTO], recibí de [APELLIDO Y NOMBRE DEL LOCATARIO], DNI
[DOCUMENTO], la suma de [MONEDA] [MONTO] (en letras: [MONTO EN LETRAS]).</p>

<p><strong>Concepto:</strong> pago de alquiler correspondiente al periodo [MES/ANO] del inmueble ubicado en
[DIRECCION], Paso de los Libres, Corrientes.</p>
<p><strong>Incluye tambien:</strong> [expensas / servicios / otros conceptos / nada adicional].</p>
<p><strong>Medio de pago:</strong> [efectivo / transferencia / deposito] - referencia: [NRO].</p>
<p><strong>Saldo pendiente:</strong> [NINGUNO / MONTO PENDIENTE].</p>

<p><br>___________________________<br>
Firma de quien recibe</p>
"""


def _checklist_antifraude() -> str:
    return """
<p><strong>Checklist de verificacion para trato directo (comprar o alquilar sin inmobiliaria):</strong></p>
<p>Esta lista es orientativa y no reemplaza el asesoramiento de un escribano/abogado.</p>
<ol>
<li><strong>Identidad:</strong> pedi DNI del titular y verificá que coincida con quien firma/recibe dinero.</li>
<li><strong>Titularidad:</strong> solicitá escritura/titulo y pedí un informe de dominio actualizado en el
Registro de la Propiedad Inmueble de Corrientes.</li>
<li><strong>Inhibiciones y gravamenes:</strong> verificá inhibiciones, embargos o hipotecas.</li>
<li><strong>Deudas y servicios:</strong> pedí libre deuda municipal, de rentas/aguas (segun corresponda) y
comprobantes de luz, gas, agua e internet.</li>
<li><strong>Estado del inmueble:</strong> recorreló, sacá fotos/video del estado y dejá inventario por escrito.</li>
<li><strong>Pagos:</strong> evitá entregar dinero en efectivo sin recibo firmado. Preferí transferencia con
comprobante y recibo con DNI, monto, fecha y concepto.</li>
<li><strong>Contrato:</strong> firmá un contrato claro (partes, precio, plazo, garantia, rescisión, entrega).
Para alquileres, conservá comprobantes y verificá la normativa vigente.</li>
<li><strong>Señas/reservas:</strong> dejá por escrito qué pasa si alguna parte se arrepiente y hasta qué fecha.</li>
<li><strong>Senales de alerta:</strong> apuro para pagar, negativa a mostrar documentos, precio muy por debajo
del mercado, o datos que no coinciden.</li>
<li><strong>Cierre seguro:</strong> para compraventa, hacé la operación con escribania de confianza.</li>
</ol>
"""


TEMPLATES = [
    {
        "slug": "alquiler-vivienda",
        "title": "Contrato de alquiler de vivienda (modelo orientativo)",
        "kind": "alquiler",
        "description": "Modelo editable para locacion de vivienda entre particulares. Completa plazo, precio, actualizacion y garantia segun lo pactado y la normativa vigente.",
        "body": _contract_alquiler_vivienda(),
    },
    {
        "slug": "alquiler-temporal",
        "title": "Contrato de alquiler temporal (turistico/transitorio)",
        "kind": "alquiler_temporal",
        "description": "Para alquiler por dias o temporada: fechas, precio, sena, deposito y reglas de convivencia.",
        "body": _contract_alquiler_temporal(),
    },
    {
        "slug": "compraventa",
        "title": "Boleto / compromiso de compraventa (modelo orientativo)",
        "kind": "venta",
        "description": "Acuerdo previo entre comprador y vendedor: precio, sena, plazos y condiciones para escriturar.",
        "body": _contract_compraventa(),
    },
    {
        "slug": "recibo-sena-reserva",
        "title": "Recibo de sena / reserva de inmueble",
        "kind": "reserva",
        "description": "Deja constancia escrita del dinero entregado para reservar una casa/depto y el plazo para firmar.",
        "body": _recibo_sena(),
    },
    {
        "slug": "recibo-pago-alquiler",
        "title": "Recibo de pago de alquiler",
        "kind": "recibo",
        "description": "Recibo simple para dejar constancia de un pago de alquiler (periodo, monto y medio de pago).",
        "body": _recibo_pago_alquiler(),
    },
    {
        "slug": "checklist-verificacion-segura",
        "title": "Checklist anti-estafa para alquilar o comprar directo",
        "kind": "guia",
        "description": "Lista de verificacion antes de entregar dinero: identidad, dominio, inhibiciones, deudas y senales de alerta.",
        "body": _checklist_antifraude(),
    },
]

_SLUGS = {t["slug"]: t for t in TEMPLATES}


def _render(template: dict) -> str:
    return f"""<!DOCTYPE html>
<html lang=\"es\">
<head>
<meta charset=\"utf-8\">
<title>{template['title']} - LibreInmuebles</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; max-width: 820px; margin: 40px auto;
         padding: 0 24px; color: #1f2937; line-height: 1.6; }}
  header {{ text-align: center; border-bottom: 2px solid #0f766e; padding-bottom: 12px; margin-bottom: 20px; }}
  h1 {{ font-size: 22px; color: #0f766e; margin: 0 0 4px; }}
  h2 {{ font-size: 13px; font-weight: 400; color: #6b7280; margin: 0; }}
  h3 {{ font-size: 17px; margin-top: 28px; }}
  .aviso {{ background: #ecfdf5; border: 1px solid #10b981; color: #065f46; border-radius: 8px;
            padding: 12px 14px; font-size: 13px; margin: 20px 0; }}
  p, li {{ text-align: justify; }}
</style>
</head>
<body>
<header>
  <h1>{template['title']}</h1>
  <h2>Generado por LibreInmuebles - Paso de los Libres, Corrientes - Fecha: [FECHA]</h2>
</header>
<div class=\"aviso\">{DISCLAIMER}</div>
{template['body']}
</body>
</html>"""


@router.get("/templates", summary="Lista de plantillas legales disponibles")
def list_templates() -> dict:
    return {
        "templates": [
            {
                "slug": t["slug"],
                "title": t["title"],
                "kind": t["kind"],
                "description": t["description"],
            }
            for t in TEMPLATES
        ]
    }


@router.get(
    "/templates/{slug}/download",
    summary="Descargar plantilla (documento .doc editable)",
)
def download_template(slug: str) -> Response:
    template = _SLUGS.get(slug)
    if template is None:
        return JSONResponse(status_code=404, content={"detail": "Plantilla no encontrada."})
    html = _render(template)
    filename = f"libreinmuebles-{slug}.doc"
    return Response(
        content=html,
        media_type="application/msword",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
