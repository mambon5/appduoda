from io import BytesIO
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


NAVY = colors.HexColor('#1e3a8a')
LIGHT_BG = colors.HexColor('#f1f5f9')
BORDER = colors.HexColor('#cbd5e1')


def _styled_table(data, col_widths=None, align_right_cols=()):
    table = Table(data, colWidths=col_widths, repeatRows=1)
    style = [
        ('BACKGROUND', (0, 0), (-1, 0), NAVY),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8.5),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 7),
        ('TOPPADDING', (0, 0), (-1, 0), 7),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 5),
        ('TOPPADDING', (0, 1), (-1, -1), 5),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ('GRID', (0, 0), (-1, -1), 0.5, BORDER),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]
    for col in align_right_cols:
        style.append(('ALIGN', (col, 0), (col, -1), 'RIGHT'))
    table.setStyle(TableStyle(style))
    return table


def generar_liquidacio_pdf(ctx):
    """Genera el PDF de liquidació a partir del context calculat per la vista."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm)

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('DuodaTitle', parent=styles['Heading1'], textColor=NAVY, fontSize=16, spaceAfter=4)
    h2_style = ParagraphStyle('DuodaH2', parent=styles['Heading2'], textColor=NAVY, fontSize=11.5, spaceBefore=12, spaceAfter=6)
    meta_style = ParagraphStyle('DuodaMeta', parent=styles['Normal'], textColor=colors.HexColor('#475569'), fontSize=9, spaceAfter=10)

    elements = [
        Paragraph("CE Duoda — Informe de Liquidació", title_style),
        Paragraph(
            f"<b>Període:</b> {ctx['periode_label']} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Generat:</b> {datetime.now().strftime('%d/%m/%Y %H:%M')}",
            meta_style,
        ),
    ]

    # 1. Resum Ingressos i Despeses
    elements.append(Paragraph("1. Resum Global (Ingressos vs Despeses)", h2_style))
    resum_data = [
        ["Concepte", "Import"],
        ["Total Ingressos (Pagaments de pares)", f"{ctx['total_recaptat']:.2f} €"],
        ["Total Salaris Meritats (Classes fetes)", f"{ctx['total_cost_professors']:.2f} €"],
        ["Total Salaris Pagats a Professors", f"{ctx['total_pagat_professors']:.2f} €"],
        ["Total Despeses del Negoci (Lloguer, subministraments, etc.)", f"{ctx['total_despeses_negoci']:.2f} €"],
        ["Despesa Total Pagada (Salaris + Negoci)", f"{ctx['total_despeses_empresa']:.2f} €"],
        ["Saldo Pendent de Pagar a Professors", f"{ctx['total_pendent_professors']:.2f} €"],
        ["Marge Net (Ingressos - Salaris Meritats - Despeses Negoci)", f"{ctx['marge_net']:.2f} €"],
        ["Flux de Caixa (Ingressos - Despesa Total Pagada)", f"{ctx['flux_caixa']:.2f} €"],
    ]
    elements.append(_styled_table(resum_data, col_widths=[130 * mm, 50 * mm], align_right_cols=(1,)))

    # 2. Liquidació per Professor
    elements.append(Paragraph("2. Liquidació per Professor", h2_style))
    prof_rows = [["Professor", "Tarifes 1..5+ (€/h)", "Classes", "Hores", "Meritat", "Pagat (Despesa)", "Pendent"]]
    for item in ctx['resum_professors']:
        prof_rows.append([
            str(item['professor']),
            item['trams_resum'],
            str(item['num_classes']),
            f"{item['hores_fetes']:.2f} h",
            f"{item['import_profe']:.2f} €",
            f"{item['pagat_prof']:.2f} €",
            f"{item['pendent_pagar']:.2f} €",
        ])
    if len(prof_rows) == 1:
        prof_rows.append(["Sense dades", "-", "0", "0.00 h", "0.00 €", "0.00 €", "0.00 €"])
    elements.append(_styled_table(
        prof_rows,
        col_widths=[40 * mm, 42 * mm, 16 * mm, 18 * mm, 21 * mm, 23 * mm, 20 * mm],
        align_right_cols=(2, 3, 4, 5, 6),
    ))

    # 3. Recaudadors
    elements.append(Paragraph("3. Ingressos per Recaudador (Pagaments Pares)", h2_style))
    rec_rows = [["Recaudador", "Total Recollit"]]
    for r in ctx['recaudacions']:
        nom = r['recaudador__username'] or "Sense assignar / Transferència directa"
        rec_rows.append([nom, f"{(r['total_recollit'] or 0):.2f} €"])
    if len(rec_rows) == 1:
        rec_rows.append(["No hi ha cobraments en aquest període", "0.00 €"])
    elements.append(_styled_table(rec_rows, col_widths=[130 * mm, 50 * mm], align_right_cols=(1,)))

    # 4. Despeses del Negoci
    elements.append(Paragraph("4. Despeses del Negoci (Lloguer, Subministraments, etc.)", h2_style))
    desp_rows = [["Data", "Concepte", "Pagat per", "Categoria / Tipus", "Factura", "Import"]]
    for d in ctx.get('despeses_negoci', []):
        factura_txt = f"Sí ({d.numero_factura})" if d.te_factura and d.numero_factura else ("Sí" if d.te_factura else "No")
        desp_rows.append([
            d.data.strftime('%d/%m/%Y'),
            d.concepte,
            d.nom_pagador,
            f"{d.get_categoria_display()} ({d.get_periodicitat_display()})",
            factura_txt,
            f"{d.import_pagat:.2f} €",
        ])
    if len(desp_rows) == 1:
        desp_rows.append(["-", "Sense despeses del negoci en aquest període", "-", "-", "-", "0.00 €"])
    elements.append(_styled_table(
        desp_rows,
        col_widths=[20 * mm, 46 * mm, 30 * mm, 42 * mm, 20 * mm, 22 * mm],
        align_right_cols=(5,),
    ))

    # 5. Salaris Pagats a Professors
    elements.append(Paragraph("5. Salaris Pagats a Professors (Despesa)", h2_style))
    sal_rows = [["Data", "Professor", "Concepte", "Mètode", "Import"]]
    for pp in ctx.get('pagaments_professors', []):
        sal_rows.append([
            pp.data.strftime('%d/%m/%Y'),
            str(pp.professor),
            pp.concepte or "-",
            pp.metode_pagament,
            f"-{pp.import_pagat:.2f} €",
        ])
    if len(sal_rows) == 1:
        sal_rows.append(["-", "Sense salaris pagats en aquest període", "-", "-", "0.00 €"])
    elements.append(_styled_table(
        sal_rows,
        col_widths=[22 * mm, 46 * mm, 62 * mm, 26 * mm, 24 * mm],
        align_right_cols=(4,),
    ))

    # 6. Desglossament per Mes i Setmana
    for titol, rows in [
        ("6. Desglossament Mensual", ctx['desglossament_mensual']),
        ("7. Desglossament Setmanal", ctx['desglossament_setmanal']),
    ]:
        elements.append(Paragraph(titol, h2_style))
        t_rows = [["Període", "Ingressos", "Salaris Merit.", "Salaris Pag.", "Desp. Negoci", "Marge Net"]]
        for r in rows:
            t_rows.append([
                r['label'],
                f"{r['ingressos']:.2f} €",
                f"{r['meritat']:.2f} €",
                f"{r['pagat']:.2f} €",
                f"{r['despeses_negoci']:.2f} €",
                f"{r['marge']:.2f} €",
            ])
        if len(t_rows) == 1:
            t_rows.append(["Sense moviments", "0.00 €", "0.00 €", "0.00 €", "0.00 €", "0.00 €"])
        elements.append(_styled_table(
            t_rows,
            col_widths=[50 * mm, 26 * mm, 26 * mm, 26 * mm, 26 * mm, 26 * mm],
            align_right_cols=(1, 2, 3, 4, 5),
        ))

    elements.append(Spacer(1, 6 * mm))
    doc.build(elements)
    return buf.getvalue()


def generar_classes_pdf(resum_mensual, resum_setmanal, classes_list, filtre_label="Totes"):
    """Genera el PDF amb el resum mensual, setmanal i el detall total de classes (diners generats)."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('DuodaTitle', parent=styles['Heading1'], textColor=NAVY, fontSize=16, spaceAfter=4)
    h2_style = ParagraphStyle('DuodaH2', parent=styles['Heading2'], textColor=NAVY, fontSize=11.5, spaceBefore=12, spaceAfter=6)
    meta_style = ParagraphStyle('DuodaMeta', parent=styles['Normal'], textColor=colors.HexColor('#475569'), fontSize=9, spaceAfter=10)

    elements = [
        Paragraph("CE Duoda — Informe de Classes", title_style),
        Paragraph(f"<b>Filtre:</b> {filtre_label} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Generat:</b> {datetime.now().strftime('%d/%m/%Y %H:%M')}", meta_style),
        Paragraph("1. Resum Mensual", h2_style),
    ]
    resum_rows = [["Mes", "Classes", "Hores", "Total Generat"]]
    for r in resum_mensual:
        resum_rows.append([r['label'], str(r['count']), f"{r['hores']:.2f} h", f"{r['generat']:.2f} €"])
    if len(resum_rows) == 1:
        resum_rows.append(["Sense dades", "0", "0.00 h", "0.00 €"])
    elements.append(_styled_table(resum_rows, col_widths=[65 * mm, 30 * mm, 40 * mm, 45 * mm], align_right_cols=(1, 2, 3)))

    elements.append(Paragraph("2. Desglossament Setmanal", h2_style))
    setm_rows = [["Setmana", "Classes", "Hores", "Total Generat"]]
    for r in resum_setmanal:
        setm_rows.append([r['label'], str(r['count']), f"{r['hores']:.2f} h", f"{r['generat']:.2f} €"])
    if len(setm_rows) == 1:
        setm_rows.append(["Sense dades", "0", "0.00 h", "0.00 €"])
    elements.append(_styled_table(setm_rows, col_widths=[65 * mm, 30 * mm, 40 * mm, 45 * mm], align_right_cols=(1, 2, 3)))

    elements.append(Paragraph(f"3. Total de Classes ({len(classes_list)})", h2_style))
    cls_rows = [["Data", "Hora", "Professor", "Alumnes", "Durada", "Generat"]]
    for c in classes_list:
        alumnes_txt = ", ".join(f"{a.nom} {a.cognoms}" for a in c.alumnes.all())
        cls_rows.append([
            c.data.strftime('%d/%m/%Y'),
            c.hora_inici.strftime('%H:%M'),
            str(c.professor),
            alumnes_txt or "-",
            f"{c.durada_minuts} min",
            f"{c.import_alumnes:.2f} €",
        ])
    if len(cls_rows) == 1:
        cls_rows.append(["-", "-", "Sense classes", "-", "-", "0.00 €"])
    elements.append(_styled_table(cls_rows, col_widths=[22 * mm, 16 * mm, 38 * mm, 62 * mm, 20 * mm, 22 * mm], align_right_cols=(4, 5)))

    doc.build(elements)
    return buf.getvalue()


def generar_ingressos_pdf(resum_mensual, ingressos_list, filtre_label="Tots"):
    """Genera el PDF amb el resum mensual i el detall total d'ingressos."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('DuodaTitle', parent=styles['Heading1'], textColor=NAVY, fontSize=16, spaceAfter=4)
    h2_style = ParagraphStyle('DuodaH2', parent=styles['Heading2'], textColor=NAVY, fontSize=11.5, spaceBefore=12, spaceAfter=6)
    meta_style = ParagraphStyle('DuodaMeta', parent=styles['Normal'], textColor=colors.HexColor('#475569'), fontSize=9, spaceAfter=10)

    elements = [
        Paragraph("CE Duoda — Informe d'Ingressos", title_style),
        Paragraph(f"<b>Filtre:</b> {filtre_label} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Generat:</b> {datetime.now().strftime('%d/%m/%Y %H:%M')}", meta_style),
        Paragraph("1. Resum Mensual", h2_style),
    ]
    resum_rows = [["Mes", "Pagaments", "Hores", "Total Ingressat"]]
    for r in resum_mensual:
        resum_rows.append([r['label'], str(r['count']), f"{r['hores']:.2f} h", f"{r['import_total']:.2f} €"])
    if len(resum_rows) == 1:
        resum_rows.append(["Sense dades", "0", "0.00 h", "0.00 €"])
    elements.append(_styled_table(resum_rows, col_widths=[65 * mm, 30 * mm, 40 * mm, 45 * mm], align_right_cols=(1, 2, 3)))

    elements.append(Paragraph(f"2. Total d'Ingressos ({len(ingressos_list)})", h2_style))
    ing_rows = [["Data", "Recaudador", "Alumne(s)", "Hores", "Mètode", "Import"]]
    for p in ingressos_list:
        alumnes_txt = ", ".join(f"{a.nom} {a.cognoms}" for a in p.alumnes.all())
        rec = p.recaudador.username if p.recaudador else "-"
        if p.recaudador and getattr(p.recaudador, 'professor_profile', None):
            prof = p.recaudador.professor_profile
            rec = f"{prof.nom} {prof.cognoms}"
        ing_rows.append([
            p.data.strftime('%d/%m/%Y'),
            rec,
            alumnes_txt or "-",
            f"{p.hores_pagades:.2f} h",
            p.metode_pagament,
            f"{p.import_pagat:.2f} €",
        ])
    if len(ing_rows) == 1:
        ing_rows.append(["-", "-", "Sense ingressos", "-", "-", "0.00 €"])
    elements.append(_styled_table(ing_rows, col_widths=[22 * mm, 36 * mm, 58 * mm, 18 * mm, 24 * mm, 22 * mm], align_right_cols=(3, 5)))

    doc.build(elements)
    return buf.getvalue()
