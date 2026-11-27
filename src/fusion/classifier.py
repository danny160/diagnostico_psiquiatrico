import re

class ThemeManager:
    @staticmethod
    def get_tokens():
        return {
            "surface": "#FFFFFF",
            "surface_sec": "#EDF1F6",
            "text_main": "#263449",
            "text_sec": "#68778C",
            "border": "#DFE5ED",
            "blue": "#91B8D8",
            "lavender": "#B7A8D9",
            "sage": "#91B9A8"
        }

theme_manager = ThemeManager()


class DiagnosticFusion:
    @staticmethod
    def process_multimodal_data(data):
        """
        Multimodal fusion algorithm for psychiatric evaluation across 10 clinical dimensions:
        1. Depresión y Anhedonia
        2. Ansiedad e Inquietud
        3. Estrés y Sobrecarga Emocional
        4. Trastorno Bipolar / Episodios Maníacos o Hipomaníacos
        5. Síntomas Psicóticos / Experiencias Perceptivas Inusuales
        6. Riesgo Suicida y Autolesión (Alerta Crítica)
        7. Alteraciones Cognitivas y Procesamiento Mental
        8. Alteraciones del Sueño y Ritmo Circadiano
        9. Cambios Emocionales / Labilidad Afectiva
        10. Dificultades en Relaciones Interpersonales y Aislamiento

        Fuses:
        - NLP semantic marker density across turns.
        - Librosa acoustic parameters (F0, speech rate, pauses, vocal jitter, shimmer).
        - MediaPipe facial microexpression proportions (neutral, sad, anxious, happy).
        
        Preserves legacy fields (dep_prob, anx_prob, flat_index, severity, diagnostic_label, conclusion_html)
        while providing 'dimensions' and 'critical_alerts'.
        """
        acoustics = data.get("acoustic_analysis", {})
        facial = data.get("facial_analysis", {})
        nlp = data.get("nlp_analysis", {})
        nlp_counts = nlp.get("counts", {})

        def parse_float(val, default=0.0):
            if not val:
                return default
            try:
                matches = re.findall(r"[-+]?\d*\.\d+|\d+", str(val))
                if matches:
                    return float(matches[0])
                return default
            except Exception:
                return default

        has_voice = acoustics.get("has_voice", False)
        total_facial_frames = facial.get("total_frames", 0)
        has_facial_data = total_facial_frames > 15

        # Acoustic parameters
        f0_mean_val = parse_float(acoustics.get("f0_mean", "0"))
        f0_status = acoustics.get("f0_status", "Sin voz detectable")
        jitter_val = parse_float(acoustics.get("jitter", "0"))
        jitter_status = acoustics.get("jitter_status", "N/A")
        shimmer_val = parse_float(acoustics.get("shimmer", "0"))
        shimmer_status = acoustics.get("shimmer_status", "N/A")
        speech_rate_val = parse_float(acoustics.get("speech_rate", "0"))
        speech_rate_status = acoustics.get("speech_rate_status", "Sin habla")
        avg_pause_val = parse_float(acoustics.get("avg_pause", "0"))
        avg_pause_status = acoustics.get("avg_pause_status", "N/A")

        # Facial parameters
        neutral_val = parse_float(facial.get("neutral", "0")) if has_facial_data else 0.0
        happy_val = parse_float(facial.get("happy", "0")) if has_facial_data else 0.0
        sad_val = parse_float(facial.get("sad", "0")) if has_facial_data else 0.0
        anxious_val = parse_float(facial.get("anxious", "0")) if has_facial_data else 0.0

        # NLP keyword counts for all 10 clinical categories
        nlp_dep = nlp_counts.get("depresion", 0)
        nlp_anx = nlp_counts.get("ansiedad", 0)
        nlp_est = nlp_counts.get("estres", 0)
        nlp_bip = nlp_counts.get("bipolar", 0)
        nlp_psi = nlp_counts.get("psicoticos", 0)
        nlp_sui = nlp_counts.get("suicida", 0)
        nlp_cog = nlp_counts.get("cognitivo", 0)
        nlp_sue = nlp_counts.get("sueno", 0)
        nlp_lab = nlp_counts.get("labilidad", 0)
        # Check both "interpersonal" and legacy "aislamiento"
        nlp_int = nlp_counts.get("interpersonal", nlp_counts.get("aislamiento", 0))

        nlp_summary = nlp.get("summary", "Sin contenido verbal analizado.")

        critical_alerts = []

        # =====================================================================
        # 1. DEPRESIÓN Y ANHEDONIA
        # =====================================================================
        dep_raw = 5.0
        dep_raw += min(45.0, (nlp_dep * 12.0) + (nlp_int * 4.0))
        if has_facial_data:
            facial_dep_factor = (neutral_val * 0.35) + (sad_val * 1.5)
            if facial_dep_factor > 25.0:
                dep_raw += min(25.0, ((facial_dep_factor - 25.0) / 75.0) * 25.0)
        if has_voice:
            acoustic_dep = 0.0
            if "Bradilalia" in speech_rate_status or (0 < speech_rate_val < 110):
                acoustic_dep += 14.0
            if "Prolongadas" in avg_pause_status or avg_pause_val > 1.8:
                acoustic_dep += 8.0
            if "Monótono" in f0_status:
                acoustic_dep += 8.0
            dep_raw += min(30.0, acoustic_dep)
        dep_prob = min(96.0, max(5.0, dep_raw))

        # =====================================================================
        # 2. ANSIEDAD E INQUIETUD
        # =====================================================================
        anx_raw = 5.0
        anx_raw += min(45.0, (nlp_anx * 14.0) + (nlp_est * 4.0))
        if has_facial_data:
            anx_raw += min(30.0, anxious_val * 1.5)
        if has_voice:
            acoustic_anx = 0.0
            if "Elevado" in jitter_status or jitter_val > 1.4:
                acoustic_anx += 12.0
            if "Elevado" in shimmer_status or shimmer_val > 2.5:
                acoustic_anx += 13.0
            if speech_rate_val > 150:
                acoustic_anx += 5.0
            anx_raw += min(25.0, acoustic_anx)
        anx_prob = min(96.0, max(5.0, anx_raw))

        # =====================================================================
        # 3. ESTRÉS Y SOBRECARGA EMOCIONAL
        # =====================================================================
        est_raw = 5.0
        est_raw += min(50.0, (nlp_est * 16.0) + (nlp_anx * 5.0))
        if has_facial_data:
            est_raw += min(25.0, anxious_val * 1.2)
        if has_voice:
            acoustic_est = 0.0
            if "Elevado" in shimmer_status or shimmer_val > 2.5:
                acoustic_est += 12.0
            if "Elevado" in jitter_status or jitter_val > 1.4:
                acoustic_est += 8.0
            est_raw += min(20.0, acoustic_est)
        est_prob = min(95.0, max(5.0, est_raw))

        # =====================================================================
        # 4. TRASTORNO BIPOLAR / EPISODIOS MANÍACOS O HIPOMANÍACOS
        # =====================================================================
        bip_raw = 5.0
        bip_nlp = nlp_bip * 22.0
        if nlp_bip > 0 and nlp_sue > 0:
            bip_nlp += 10.0  # Co-occurrence of mania + sleep reduction
        bip_raw += min(55.0, bip_nlp)
        if has_voice:
            acoustic_bip = 0.0
            if "Taquilalia" in speech_rate_status or speech_rate_val > 165:
                acoustic_bip += 24.0
            if avg_pause_val > 0 and avg_pause_val < 0.65 and speech_rate_val > 140:
                acoustic_bip += 12.0
            if f0_mean_val > 225:
                acoustic_bip += 6.0
            bip_raw += min(35.0, acoustic_bip)
        if has_facial_data and happy_val > 35.0 and (speech_rate_val > 150 or nlp_bip > 0):
            bip_raw += 10.0
        bip_prob = min(96.0, max(5.0, bip_raw))

        # =====================================================================
        # 5. POSIBLES SÍNTOMAS PSICÓTICOS
        # =====================================================================
        psi_raw = 5.0
        if nlp_psi > 0:
            # Significant linguistic indicators of psychosis
            psi_raw = max(65.0, 50.0 + (nlp_psi * 15.0))
            critical_alerts.append({
                "type": "psicoticos",
                "title": "⚠️ ATENCIÓN CLÍNICA: POSIBLES SÍNTOMAS PSICÓTICOS",
                "message": (
                    "Se han identificado marcadores lingüísticos de experiencias perceptivas inusuales, "
                    "ideación delirante o desorganización del pensamiento. Se recomienda realizar una valoración "
                    "exhaustiva del juicio de realidad y estructuración cognitiva."
                ),
                "severity": "alto",
                "color": "#8b5cf6",
                "icon": "🌀",
                "hits": nlp_psi
            })
        else:
            # Subtle incongruence heuristics
            if has_facial_data and neutral_val > 75.0 and (nlp_anx > 2 or nlp_dep > 2):
                psi_raw += 10.0
        psi_prob = min(98.0, max(5.0, psi_raw))

        # =====================================================================
        # 6. RIESGO SUICIDA Y AUTOLESIÓN (ALERTA CRÍTICA DE MÁXIMA PRIORIDAD)
        # =====================================================================
        sui_raw = 5.0
        if nlp_sui > 0:
            # Urgent high priority trigger
            sui_raw = max(80.0, 75.0 + (nlp_sui * 10.0))
            if dep_prob > 60.0:
                sui_raw = min(99.0, sui_raw + 10.0)
            critical_alerts.insert(0, {
                "type": "suicida",
                "title": "🚨 ALERTA CRÍTICA: RIESGO SUICIDA / AUTOLESIÓN DETECTADO",
                "message": (
                    "El análisis semántico ha detectado expresiones de desesperanza extrema, pensamientos de muerte "
                    "o intencionalidad autolítica. Se aconseja activar inmediatamente el protocolo de seguridad vital, "
                    "supervisión médica continua y valoración de urgencia."
                ),
                "severity": "critico",
                "color": "#dc2626",
                "icon": "🚨",
                "hits": nlp_sui
            })
        else:
            # Secondary preventive risk if severe depression is present
            if dep_prob >= 80.0:
                sui_raw = 20.0
            elif dep_prob >= 65.0:
                sui_raw = 12.0
        sui_prob = min(99.0, max(5.0, sui_raw))

        # =====================================================================
        # 7. ALTERACIONES COGNITIVAS
        # =====================================================================
        cog_raw = 5.0
        cog_raw += min(50.0, nlp_cog * 18.0)
        if has_voice:
            acoustic_cog = 0.0
            if (0 < speech_rate_val < 100) or "Bradilalia" in speech_rate_status:
                acoustic_cog += 16.0
            if avg_pause_val > 2.0 or "Prolongadas" in avg_pause_status:
                acoustic_cog += 18.0
            cog_raw += min(34.0, acoustic_cog)
        if has_facial_data and neutral_val > 70.0:
            cog_raw += 10.0
        cog_prob = min(95.0, max(5.0, cog_raw))

        # =====================================================================
        # 8. ALTERACIONES DEL SUEÑO
        # =====================================================================
        sue_raw = 5.0
        sue_raw += min(60.0, nlp_sue * 22.0)
        if nlp_sue > 0 and (dep_prob > 50.0 or anx_prob > 50.0 or bip_prob > 50.0):
            sue_raw += 15.0
        sue_prob = min(95.0, max(5.0, sue_raw))

        # =====================================================================
        # 9. CAMBIOS EMOCIONALES / LABILIDAD AFECTIVA
        # =====================================================================
        lab_raw = 5.0
        lab_raw += min(50.0, nlp_lab * 20.0)
        if has_facial_data and sad_val > 10.0 and happy_val > 10.0:
            lab_raw += 15.0  # Emotional fluctuations
        if has_voice:
            acoustic_lab = 0.0
            if "Elevado" in jitter_status or jitter_val > 1.4:
                acoustic_lab += 10.0
            if "Elevado" in shimmer_status or shimmer_val > 2.5:
                acoustic_lab += 10.0
            lab_raw += min(20.0, acoustic_lab)
        lab_prob = min(95.0, max(5.0, lab_raw))

        # =====================================================================
        # 10. DIFICULTADES EN LAS RELACIONES INTERPERSONALES Y AISLAMIENTO
        # =====================================================================
        int_raw = 5.0
        int_raw += min(55.0, nlp_int * 16.0)
        if has_facial_data and neutral_val > 65.0:
            int_raw += 15.0  # Social detachment / lack of facial engagement
        if dep_prob > 60.0 and nlp_int > 0:
            int_raw += 12.0
        int_prob = min(95.0, max(5.0, int_raw))

        # =====================================================================
        # 11. ÍNDICE DE AFECTO PLANO (LEGACY KEY PRESERVATION)
        # =====================================================================
        if has_facial_data:
            flat_score = 0.7 * neutral_val
            if has_voice and "Monótono" in f0_status:
                flat_score += 25.0
            flat_index = min(98.0, max(5.0, flat_score))
        else:
            flat_index = 0.0

        # Helper for alert level, color and label
        def get_alert_info(prob, is_suicide=False, is_psychotic=False):
            if is_suicide and nlp_sui > 0:
                return "🚨 Crítico Inmediato", "#dc2626", "Crítico"
            if is_psychotic and nlp_psi > 0:
                return "⚠️ Atención Alta", "#8b5cf6", "Alto"
            if prob >= 70.0:
                return "Alerta Alta", "#ef4444", "Alto"
            elif prob >= 38.0:
                return "Alerta Media", "#f59e0b", "Moderado"
            else:
                return "Alerta Baja", "#10b981", "Bajo"

        dep_alert, dep_color, dep_level = get_alert_info(dep_prob)
        anx_alert, anx_color, anx_level = get_alert_info(anx_prob)
        est_alert, est_color, est_level = get_alert_info(est_prob)
        bip_alert, bip_color, bip_level = get_alert_info(bip_prob)
        psi_alert, psi_color, psi_level = get_alert_info(psi_prob, is_psychotic=True)
        sui_alert, sui_color, sui_level = get_alert_info(sui_prob, is_suicide=True)
        cog_alert, cog_color, cog_level = get_alert_info(cog_prob)
        sue_alert, sue_color, sue_level = get_alert_info(sue_prob)
        lab_alert, lab_color, lab_level = get_alert_info(lab_prob)
        int_alert, int_color, int_level = get_alert_info(int_prob)
        flat_alert, flat_color, _ = get_alert_info(flat_index)

        # Global Severity Rating
        if sui_prob >= 75.0 or psi_prob >= 70.0:
            severity = "Crítico"
            severity_color = "#dc2626"
        elif any(p >= 65.0 for p in [dep_prob, anx_prob, est_prob, bip_prob, cog_prob]):
            severity = "Alto"
            severity_color = "#ef4444"
        elif any(p >= 38.0 for p in [dep_prob, anx_prob, est_prob, bip_prob, cog_prob, sue_prob, lab_prob, int_prob]):
            severity = "Moderado"
            severity_color = "#f59e0b"
        else:
            severity = "Bajo"
            severity_color = "#10b981"

        # Structured Dimensions Dictionary
        dimensions = {
            "depresion": {
                "key": "depresion",
                "name": "Depresión y Anhedonia",
                "icon": "🌧️",
                "score": round(dep_prob, 1),
                "prob_str": f"{dep_prob:.0f}%",
                "alert": dep_alert,
                "color": dep_color,
                "level": dep_level,
                "description": "Tristeza persistente, pérdida de interés, desesperanza, culpa y disminución de energía.",
                "hits": nlp_dep
            },
            "ansiedad": {
                "key": "ansiedad",
                "name": "Ansiedad e Inquietud",
                "icon": "⚡",
                "score": round(anx_prob, 1),
                "prob_str": f"{anx_prob:.0f}%",
                "alert": anx_alert,
                "color": anx_color,
                "level": anx_level,
                "description": "Preocupación excesiva, nerviosismo, inquietud psicomotora y tensión muscular.",
                "hits": nlp_anx
            },
            "estres": {
                "key": "estres",
                "name": "Estrés y Sobrecarga",
                "icon": "💥",
                "score": round(est_prob, 1),
                "prob_str": f"{est_prob:.0f}%",
                "alert": est_alert,
                "color": est_color,
                "level": est_level,
                "description": "Tensión continua, irritabilidad, sobrecarga emocional, burnout y dificultad para afrontar situaciones.",
                "hits": nlp_est
            },
            "bipolar": {
                "key": "bipolar",
                "name": "Trastorno Bipolar / Manía",
                "icon": "🎭",
                "score": round(bip_prob, 1),
                "prob_str": f"{bip_prob:.0f}%",
                "alert": bip_alert,
                "color": bip_color,
                "level": bip_level,
                "description": "Posibles episodios de manía/hipomanía, energía desmedida, reducción de sueño y habla acelerada.",
                "hits": nlp_bip
            },
            "psicoticos": {
                "key": "psicoticos",
                "name": "Síntomas Psicóticos",
                "icon": "🌀",
                "score": round(psi_prob, 1),
                "prob_str": f"{psi_prob:.0f}%",
                "alert": psi_alert,
                "color": psi_color,
                "level": psi_level,
                "description": "Alteraciones en el pensamiento, discurso desorganizado y experiencias perceptivas inusuales.",
                "hits": nlp_psi
            },
            "suicida": {
                "key": "suicida",
                "name": "Riesgo Suicida / Autolesión",
                "icon": "🚨",
                "score": round(sui_prob, 1),
                "prob_str": f"{sui_prob:.0f}%",
                "alert": sui_alert,
                "color": sui_color,
                "level": sui_level,
                "description": "Expresiones de desesperanza extrema, pensamientos de muerte, autolesión o intencionalidad autolítica.",
                "hits": nlp_sui
            },
            "cognitivo": {
                "key": "cognitivo",
                "name": "Alteraciones Cognitivas",
                "icon": "🧠",
                "score": round(cog_prob, 1),
                "prob_str": f"{cog_prob:.0f}%",
                "alert": cog_alert,
                "color": cog_color,
                "level": cog_level,
                "description": "Dificultades de memoria, atención, concentración, bradipsiquia y organización del pensamiento.",
                "hits": nlp_cog
            },
            "sueno": {
                "key": "sueno",
                "name": "Alteraciones del Sueño",
                "icon": "🌙",
                "score": round(sue_prob, 1),
                "prob_str": f"{sue_prob:.0f}%",
                "alert": sue_alert,
                "color": sue_color,
                "level": sue_level,
                "description": "Insomnio de conciliación/mantenimiento, alteración en horarios circadianos o hipersomnia.",
                "hits": nlp_sue
            },
            "labilidad": {
                "key": "labilidad",
                "name": "Cambios Emocionales / Labilidad",
                "icon": "🌊",
                "score": round(lab_prob, 1),
                "prob_str": f"{lab_prob:.0f}%",
                "alert": lab_alert,
                "color": lab_color,
                "level": lab_level,
                "description": "Labilidad afectiva, irritabilidad súbita, frustración, enojo repentino y variaciones del humor.",
                "hits": nlp_lab
            },
            "interpersonal": {
                "key": "interpersonal",
                "name": "Relaciones Interpersonales",
                "icon": "👥",
                "score": round(int_prob, 1),
                "prob_str": f"{int_prob:.0f}%",
                "alert": int_alert,
                "color": int_color,
                "level": int_level,
                "description": "Conflictos recurrentes, problemas para relacionarse, desconfianza y aislamiento social.",
                "hits": nlp_int
            }
        }

        # Theme Tokens for HTML output
        t = theme_manager.get_tokens()
        c_main = t.get("text_main", "#263449")
        c_sec = t.get("text_sec", "#68778C")
        c_accent = t.get("blue", "#91B8D8")
        c_border = t.get("border", "#DFE5ED")

        # HTML Acoustic Summary
        if has_voice:
            acoustic_html = f"""
                <ul style="margin: 4px 0 10px 18px; padding: 0;">
                    <li style="color:{c_sec}; margin-bottom: 4px;"><b>Frecuencia y Tono:</b> Tono fundamental medido: <b style="color:{c_main};">{f0_mean_val:.1f} Hz</b> (clasificación acústica: <b>{f0_status}</b>).</li>
                    <li style="color:{c_sec}; margin-bottom: 4px;"><b>Ritmo de Habla:</b> <b style="color:{c_main};">{speech_rate_val:.0f} palabras/minuto</b> ({speech_rate_status}), duración media de pausas: <b>{avg_pause_val:.1f} s</b> ({avg_pause_status}).</li>
                    <li style="color:{c_sec}; margin-bottom: 4px;"><b>Estabilidad Laríngea:</b> Jitter: <b style="color:{c_main};">{jitter_val:.2f}%</b> ({jitter_status}), Shimmer: <b style="color:{c_main};">{shimmer_val:.2f} dB</b> ({shimmer_status}).</li>
                </ul>
            """
        else:
            acoustic_html = f"<p style='color:{c_sec}; font-style:italic;'>No se registró suficiente actividad vocal en la pista de audio analizada.</p>"

        # HTML Facial Summary
        if has_facial_data:
            facial_html = f"""
                <ul style="margin: 4px 0 10px 18px; padding: 0;">
                    <li style="color:{c_sec}; margin-bottom: 4px;"><b>Expresión Neutral / Afecto Plano:</b> Observada en el <b style="color:{c_main};">{neutral_val:.1f}%</b> de los fotogramas analizados ({total_facial_frames} frames procesados).</li>
                    <li style="color:{c_sec}; margin-bottom: 4px;"><b>Marcadores de Tristeza / Abatimiento:</b> Detectados en el <b style="color:{c_main};">{sad_val:.1f}%</b> del tiempo.</li>
                    <li style="color:{c_sec}; margin-bottom: 4px;"><b>Microtensión Facial / Ansiedad:</b> Estimada en un <b style="color:{c_main};">{anxious_val:.1f}%</b>.</li>
                    <li style="color:{c_sec}; margin-bottom: 4px;"><b>Sonrisa / Expresividad Positiva:</b> Presente en un <b style="color:{c_main};">{happy_val:.1f}%</b>.</li>
                </ul>
            """
        else:
            facial_html = f"<p style='color:{c_sec}; font-style:italic;'>No se obtuvieron suficientes capturas faciales durante la sesión para evaluar gestos.</p>"

        # Critical alerts HTML box
        critical_alerts_html = ""
        if critical_alerts:
            alerts_items = ""
            for al in critical_alerts:
                alerts_items += f"""
                    <div style="margin-bottom: 8px; padding: 10px 14px; background: rgba(220, 38, 38, 0.08); border-left: 5px solid {al['color']}; border-radius: 6px;">
                        <div style="color: {al['color']}; font-weight: 700; font-size: 13px; display: flex; align-items: center; gap: 6px;">
                            <span>{al['icon']}</span> <span>{al['title']}</span>
                        </div>
                        <div style="color: {c_main}; font-size: 12px; margin-top: 4px; line-height: 1.45;">
                            {al['message']}
                        </div>
                    </div>
                """
            critical_alerts_html = f"""
                <div style="margin: 12px 0 18px 0;">
                    {alerts_items}
                </div>
            """

        # Table rows for the 10 dimensions
        dim_rows_html = ""
        for k, d in dimensions.items():
            badge_bg = f"{d['color']}22"
            dim_rows_html += f"""
                <tr style="border-bottom: 1px solid {c_border};">
                    <td style="padding: 6px 8px; font-weight: 600; color: {c_main};">
                        {d['icon']} {d['name']}
                    </td>
                    <td style="padding: 6px 8px; text-align: center; font-weight: bold; color: {d['color']};">
                        {d['prob_str']}
                    </td>
                    <td style="padding: 6px 8px; text-align: center;">
                        <span style="background-color: {d['color']}; color: white; padding: 2px 7px; border-radius: 4px; font-size: 10px; font-weight: bold;">
                            {d['alert']}
                        </span>
                    </td>
                    <td style="padding: 6px 8px; font-size: 11px; color: {c_sec};">
                        {d['description']}
                    </td>
                </tr>
            """

        conclusion_html = f"""
            <h3 style="color:{c_main}; margin-top:0;">Evaluación Multimodal Integral: Nivel de Severidad Global <span style="color:{severity_color}; font-weight:bold;">{severity}</span></h3>
            
            {critical_alerts_html}

            <p style="color:{c_sec}; line-height: 1.5;">
                Con base en la integración multimodal de semántica verbal, dinámica prosódica vocal y microexpresiones faciales, 
                se ha computado la matriz diagnóstica de <b>10 dimensiones psiquiátricas</b>.
            </p>

            <h4 style="color:{c_accent}; margin-bottom:8px; margin-top:16px; font-weight:700;">📊 Matriz de Evaluación Multimodal (10 Dimensiones Clínicas):</h4>
            <div style="overflow-x: auto; margin-bottom: 16px;">
                <table style="width: 100%; border-collapse: collapse; font-size: 12px; text-align: left;">
                    <thead>
                        <tr style="background: {c_border}44; color: {c_main}; border-bottom: 2px solid {c_border};">
                            <th style="padding: 7px 8px;">Dimensión Clínica</th>
                            <th style="padding: 7px 8px; text-align: center;">Probabilidad</th>
                            <th style="padding: 7px 8px; text-align: center;">Nivel de Alerta</th>
                            <th style="padding: 7px 8px;">Criterios Clave Observados</th>
                        </tr>
                    </thead>
                    <tbody>
                        {dim_rows_html}
                    </tbody>
                </table>
            </div>
            
            <h4 style="color:{c_accent}; margin-bottom:5px; margin-top:16px; font-weight:700;">1. Hallazgos Acústicos y Prosódicos:</h4>
            {acoustic_html}

            <h4 style="color:{c_accent}; margin-bottom:5px; margin-top:16px; font-weight:700;">2. Hallazgos Visuo-Faciales:</h4>
            {facial_html}

            <h4 style="color:{c_accent}; margin-bottom:5px; margin-top:16px; font-weight:700;">3. Hallazgos Lingüísticos y Semánticos (Whisper + NLP):</h4>
            <p style="color:{c_sec}; line-height: 1.45;">{nlp_summary}</p>
            
            <p style="color:{c_sec}; font-size:11px; margin-top:20px; border-top:1px solid {c_border}; padding-top:8px;">
                ⚠️ <b>Aviso Clínico Deontológico:</b> Este reporte constituye una herramienta de asistencia tecnológica basada en inteligencia artificial multimodal. El diagnóstico clínico formal, pronóstico y prescripción terapéutica son responsabilidad exclusiva del médico psiquiatra tratante tras evaluación clínica directa.
            </p>
        """

        # Detailed Diagnostic Label
        top_dims = sorted(
            [d for d in dimensions.values() if d["score"] >= 38.0],
            key=lambda x: x["score"],
            reverse=True
        )
        if top_dims:
            label_highlights = ", ".join([f"{d['name']} ({d['prob_str']})" for d in top_dims[:3]])
            diagnostic_label = f"Riesgo {severity}: {label_highlights}"
        else:
            diagnostic_label = f"Riesgo {severity} (Dep: {dep_prob:.0f}%, Ans: {anx_prob:.0f}%)"

        return {
            "dep_prob": f"{dep_prob:.0f}%",
            "dep_alert": dep_alert,
            "dep_color": dep_color,
            "anx_prob": f"{anx_prob:.0f}%",
            "anx_alert": anx_alert,
            "anx_color": anx_color,
            "flat_index": f"{flat_index:.0f}%",
            "flat_alert": flat_alert,
            "flat_color": flat_color,
            "conclusion_html": conclusion_html,
            "severity": severity,
            "diagnostic_label": diagnostic_label,
            "dimensions": dimensions,
            "critical_alerts": critical_alerts
        }
