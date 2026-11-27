import re

class TextAnalyzer:
    CLINICAL_MARKERS = {
        "depresion": {
            "keywords": [
                "depresion", "depresión", "deprimido", "deprimida", "deprimidos", "deprimidas", "depresivo", "depresiva",
                "triste", "tristeza", "llorar", "llanto", "ganas de llorar", "desanimo", "desánimo", "desanimado", "desanimada",
                "sin ganas", "sin fuerzas", "cansado", "cansada", "cansancio", "agotado", "agotada", "fatiga", "desgano",
                "vacio", "vacia", "vacío", "vacía", "vacio por dentro", "culpa", "culpable", "me siento culpable",
                "inutil", "inútil", "no sirvo para nada", "no valgo nada", "desesperanza", "sin esperanza", "todo me da igual",
                "nada me importa", "no tengo energia", "no tengo energía", "desmotivado", "desmotivada", "apatia", "apatía",
                "anhedonia", "no disfruto", "perdi el interes", "perdí el interés", "desesperanzado", "desesperanzada",
                "pena", "melancolia", "melancolía", "desolado", "desolada", "ganas de nada", "sin animo", "sin ánimo",
                "no quiero nada", "no puedo mas", "no puedo más", "pesimismo", "pesimista", "abatido", "abatida"
            ],
            "color": "#ef4444",  # Red
            "text_color": "white",
            "label": "Depresión / Desánimo",
            "icon": "🌧️"
        },
        "ansiedad": {
            "keywords": [
                "ansiedad", "ansioso", "ansiosa", "ansiosos", "ansiosas",
                "nervioso", "nerviosa", "nerviosismo", "nervios", "miedo", "temor", "angustia", "angustiado", "angustiada",
                "palpitaciones", "taquicardia", "corazon acelerado", "corazón acelerado", "pecho apretado", "opresion en el pecho", "opresión en el pecho",
                "falta de aire", "ahogo", "asfixia", "dificultad para respirar", "preocupado", "preocupada", "preocupacion", "preocupación", "preocupaciones",
                "desesperado", "desesperada", "panico", "pánico", "ataque de panico", "ataque de pánico", "crisis de panico", "crisis de pánico",
                "asustado", "asustada", "alterado", "alterada", "inquietud", "inquieto", "inquieta",
                "temblor", "temblores", "tiemblo", "sudoracion", "sudoración", "manos frias", "manos frías", "manos sudorosas",
                "agobio", "agobiado", "agobiada", "intranquilo", "intranquila", "sensacion de peligro", "sensación de peligro"
            ],
            "color": "#6366f1",  # Indigo
            "text_color": "white",
            "label": "Ansiedad / Inquietud",
            "icon": "⚡"
        },
        "estres": {
            "keywords": [
                "estres", "estrés", "estresado", "estresada", "estresante", "sobrecarga", "sobrecargado", "sobrecargada",
                "sobrepasado", "sobrepasada", "saturado", "saturada", "abrumado", "abrumada", "tension", "tensión", "tension muscular",
                "presion", "presión", "bajo presion", "bajo presión", "demasiada presion", "demasiada presión",
                "no doy mas", "no doy más", "no aguanto mas", "no aguanto más", "colapso", "colapsar", "a punto de colapsar",
                "burnout", "agotamiento mental", "irritabilidad", "intolerante", "poca paciencia", "sobrecarga laboral", "sobrecarga emocional"
            ],
            "color": "#f97316",  # Orange
            "text_color": "white",
            "label": "Estrés y Sobrecarga",
            "icon": "💥"
        },
        "bipolar": {
            "keywords": [
                "bipolar", "bipolaridad", "mania", "manía", "hipomania", "hipomanía", "maniaco", "maníaco", "episodio maniaco",
                "euforia", "euforico", "eufórico", "acelerado", "acelerada", "hiperactivo", "hiperactiva",
                "mucha energia", "mucha energía", "energia de sobra", "no necesito dormir", "duermo dos horas y como nuevo",
                "hablo muy rapido", "hablo muy rápido", "pensamientos a mil", "mente acelerada", "fuga de ideas",
                "invencible", "grandiosidad", "hacer muchos proyectos", "gastar mucho dinero", "compras compulsivas", "compras impulsivas",
                "desinhibido", "desinhibida", "cambio extremo de animo", "cambio extremo de ánimo", "subidas y bajadas extremas"
            ],
            "color": "#d946ef",  # Fuchsia
            "text_color": "white",
            "label": "Trastorno Bipolar / Manía",
            "icon": "🎭"
        },
        "psicoticos": {
            "keywords": [
                "psicosis", "psicotico", "psicótico", "delirio", "delirios", "delirando",
                "escucho voces", "oigo voces", "voces en mi cabeza", "voces que me hablan", "voces que me dicen",
                "veo cosas", "veo sombras", "alucinacion", "alucinaciones", "alucinar", "alucinando",
                "me persiguen", "me vigilan", "me estan vigilando", "me están vigilando", "me espian", "me espían", "camaras ocultas", "cámaras ocultas",
                "conspiracion", "conspiración", "persecucion", "persecución", "paranoia", "paranoico", "paranoica",
                "me quieren hacer dano", "me quieren hacer daño", "me quieren matar", "envenenar", "mensajes ocultos",
                "la television me manda mensajes", "la radio me habla", "me leen el pensamiento", "controlan mi mente", "me controlan",
                "desrealizacion", "desrealización", "despersonalizacion", "despersonalización", "el mundo parece falso", "discurso incoherente"
            ],
            "color": "#8b5cf6",  # Purple
            "text_color": "white",
            "label": "Síntomas Psicóticos",
            "icon": "🌀"
        },
        "suicida": {
            "keywords": [
                "suicidio", "suicida", "suicidarme", "quitarme la vida", "matarme", "morirme", "desearia estar muerto", "desearía estar muerto",
                "quiero morir", "quiero morirme", "desearia no despertar", "desearía no despertar", "no despertar mas", "no despertar más",
                "no vale la pena vivir", "para que vivir", "para qué vivir", "acabar con todo", "terminar con mi vida", "terminar con todo",
                "autolesion", "autolesión", "autolesionarme", "cortarme", "cortadas", "hacerme dano", "hacerme daño",
                "despedirme de todos", "dejar cartas", "estarían mejor sin mi", "estarían mejor sin mí", "soy una carga", "no encuentro salida",
                "ahorcarme", "tomarme pastillas", "lanzarme", "no quiero existir"
            ],
            "color": "#dc2626",  # Crimson / Alert Red
            "text_color": "white",
            "label": "Riesgo Suicida / Autolesión",
            "icon": "🚨"
        },
        "cognitivo": {
            "keywords": [
                "memoria", "se me olvidan las cosas", "perdida de memoria", "pérdida de memoria", "olvidadizo", "olvidadiza", "olvidos frecuentes",
                "concentracion", "concentración", "no me puedo concentrar", "me cuesta concentrarme", "desatento", "desatenta",
                "distraido", "distraído", "distraída", "mente en blanco", "confundido", "confundida", "confusion", "confusión",
                "desorientado", "desorientada", "pensamiento lento", "bloqueo mental", "me cuesta pensar", "me cuesta entender",
                "dificultad para comprender", "no retengo informacion", "no retengo información", "organizar mis ideas",
                "desorganizacion mental", "desorganización mental", "torpeza mental", "embotamiento cognitivo"
            ],
            "color": "#06b6d4",  # Cyan
            "text_color": "white",
            "label": "Alteraciones Cognitivas",
            "icon": "🧠"
        },
        "sueno": {
            "keywords": [
                "insomnio", "no puedo dormir", "duermo mal", "dificultad para dormir", "desvelo", "desvelado", "desvelada", "desvelarme",
                "me despierto en la noche", "despertar en la madrugada", "pesadillas", "pesadilla", "sueno interrumpido", "sueño interrumpido",
                "despertar precoz", "madrugar sin querer", "duermo pocas horas", "duermo dos horas", "duermo tres horas",
                "duermo demasiado", "hipersomnia", "somnolencia de dia", "somnolencia de día", "cansancio al despertar",
                "cambio de horario de sueno", "cambio de horario de sueño", "sueno cambiado", "sueño cambiado", "no descanso al dormir",
                "pastillas para dormir", "medicamento para dormir"
            ],
            "color": "#3b82f6",  # Night Blue
            "text_color": "white",
            "label": "Alteraciones del Sueño",
            "icon": "🌙"
        },
        "labilidad": {
            "keywords": [
                "cambios de humor", "variaciones de animo", "variaciones de ánimo", "humor cambiante", "estado de animo inestable",
                "labilidad", "labilidad emocional", "descontrol emocional", "frustracion", "frustración", "frustrado", "frustrada",
                "rabia", "enojo repentino", "ira", "estallo de la nada", "exploto por cualquier cosa", "del llanto a la risa",
                "lloro de repente", "lloro sin motivo", "sensible", "hipersensible", "impaciencia", "desesperacion subito", "desesperación súbito"
            ],
            "color": "#eab308",  # Amber Gold
            "text_color": "black",
            "label": "Cambios Emocionales / Labilidad",
            "icon": "🌊"
        },
        "interpersonal": {
            "keywords": [
                "aislamiento", "aislado", "aislada", "aislarme", "me aislo", "me aíslo", "alejarme", "alejado", "alejada",
                "solo", "sola", "soledad", "encerrado", "encerrada", "no quiero ver a nadie", "prefiero estar solo", "prefiero estar sola",
                "problemas con mi pareja", "conflictos familiares", "peleas", "discuto mucho", "discusiones constantes", "peleas frecuentes",
                "dificultades para relacionarme", "problemas con mis amigos", "no confio en nadie", "no confío en nadie",
                "me cuesta conectar con la gente", "rechazo social", "incomprendido", "incomprendida", "sin amigos",
                "apartado", "apartada", "incomunicado", "incomunicada", "problemas de convivencia"
            ],
            "color": "#10b981",  # Emerald Green
            "text_color": "white",
            "label": "Relaciones Interpersonales / Aislamiento",
            "icon": "👥"
        }
    }

    _VOWEL_MAP = {
        'a': '[aá]', 'á': '[aá]',
        'e': '[eé]', 'é': '[eé]',
        'i': '[ií]', 'í': '[ií]',
        'o': '[oó]', 'ó': '[oó]',
        'u': '[uúü]', 'ú': '[uúü]', 'ü': '[uúü]'
    }

    @classmethod
    def _make_flex_pattern(cls, keyword):
        """Creates an accent-insensitive regex pattern with safe Spanish word boundaries."""
        body = "".join(cls._VOWEL_MAP.get(ch, re.escape(ch)) for ch in keyword.lower())
        return r'(?<![A-Za-z0-9áéíóúÁÉÍÓÚñÑüÜ])(' + body + r')(?![A-Za-z0-9áéíóúÁÉÍÓÚñÑüÜ])'

    @classmethod
    def highlight_segment(cls, text):
        """
        Highlights clinical markers in a single string and counts occurrences across all 10 dimensions.
        Returns: (highlighted_html, counts_dict)
        """
        counts = {cat: 0 for cat in cls.CLINICAL_MARKERS}
        counts["aislamiento"] = 0  # Backwards compatibility alias for 'interpersonal'

        if not text or len(text.strip()) == 0:
            return "", counts

        matches = []
        for category, info in cls.CLINICAL_MARKERS.items():
            for keyword in info["keywords"]:
                pattern_str = cls._make_flex_pattern(keyword)
                pattern = re.compile(pattern_str, re.IGNORECASE)
                for match in pattern.finditer(text):
                    start, end = match.span()
                    matches.append((start, end, category, match.group(1)))

        matches = sorted(matches, key=lambda x: (x[0], -(x[1] - x[0])))
        filtered_matches = []
        last_end = -1
        for start, end, cat, word in matches:
            if start >= last_end:
                filtered_matches.append((start, end, cat, word))
                last_end = end

        filtered_matches = sorted(filtered_matches, key=lambda x: x[0], reverse=True)
        char_list = list(text)

        for start, end, cat, word in filtered_matches:
            counts[cat] += 1
            if cat == "interpersonal":
                counts["aislamiento"] += 1
            info = cls.CLINICAL_MARKERS[cat]
            span = (
                f'<span style="background-color: {info["color"]}; '
                f'color: {info["text_color"]}; '
                f'padding: 2px 6px; '
                f'border-radius: 4px; '
                f'font-weight: bold;">{word}</span>'
            )
            char_list[start:end] = [span]

        return "".join(char_list), counts

    @classmethod
    def analyze_dialogue(cls, dialogue, tokens=None):
        """
        Processes a diarized dialogue list [ {speaker, start, end, text, time_str}, ... ]:
        - Highlights clinical markers in speech turns for all 10 psychiatric dimensions.
        - Prioritizes symptoms in Patient turns, with automatic fallback for solo or opening turns.
        - Formats the conversation as an interactive clinical transcript with doctor/patient speech cards.
        - Computes symptom frequencies and detailed clinical diagnostic summary.
        """
        if not dialogue:
            return cls.analyze_text("")

        t = tokens or {
            "surface": "#FFFFFF",
            "surface_sec": "#EDF1F6",
            "text_main": "#263449",
            "text_sec": "#68778C",
            "border": "#DFE5ED",
            "blue": "#91B8D8",
            "lavender": "#B7A8D9",
            "sage": "#91B9A8"
        }

        total_counts = {cat: 0 for cat in cls.CLINICAL_MARKERS}
        total_counts["aislamiento"] = 0
        doc_total_counts = {cat: 0 for cat in cls.CLINICAL_MARKERS}
        doc_total_counts["aislamiento"] = 0

        turns_html = []
        doc_count = 0
        pat_count = 0

        for turn in dialogue:
            speaker = turn.get("speaker", "Paciente")
            raw_text = turn.get("text", "").strip()
            time_str = turn.get("time_str", "")

            if not raw_text:
                continue

            highlighted_text, turn_counts = cls.highlight_segment(raw_text)

            if speaker == "Psiquiatra":
                doc_count += 1
                for cat in doc_total_counts:
                    doc_total_counts[cat] += turn_counts.get(cat, 0)

                bubble = f"""
                <div style="margin-bottom: 12px; padding: 10px 14px; background-color: {t.get('surface_sec', '#EDF1F6')}; 
                            border: 1px solid {t.get('border', '#DFE5ED')}; border-left: 4px solid {t.get('blue', '#91B8D8')}; border-radius: 6px;">
                    <div style="font-size: 11px; font-weight: bold; color: {t.get('blue', '#7CA5C5')}; margin-bottom: 4px;">
                        👨‍⚕️ Psiquiatra &nbsp;•&nbsp; <span style="color: {t.get('text_sec', '#68778C')}; font-weight: normal;">{time_str}</span>
                    </div>
                    <div style="color: {t.get('text_main', '#263449')}; font-size: 13px; line-height: 1.5;">
                        {highlighted_text}
                    </div>
                </div>
                """
                turns_html.append(bubble)

            else:  # Paciente
                pat_count += 1
                for cat in total_counts:
                    total_counts[cat] += turn_counts.get(cat, 0)

                bubble = f"""
                <div style="margin-bottom: 12px; padding: 10px 14px; background-color: {t.get('surface', '#FFFFFF')}; 
                            border: 1px solid {t.get('border', '#DFE5ED')}; border-left: 4px solid {t.get('lavender', '#B7A8D9')}; border-radius: 6px;">
                    <div style="font-size: 11px; font-weight: bold; color: {t.get('lavender', '#8C7AB3')}; margin-bottom: 4px;">
                        👤 Paciente &nbsp;•&nbsp; <span style="color: {t.get('text_sec', '#68778C')}; font-weight: normal;">{time_str}</span>
                    </div>
                    <div style="color: {t.get('text_main', '#263449')}; font-size: 13px; line-height: 1.5;">
                        {highlighted_text}
                    </div>
                </div>
                """
                turns_html.append(bubble)

        # Robust Fallback: If no patient turns exist at all (e.g. solo user testing where only 1 person spoke and was tagged doctor):
        if pat_count == 0 and sum(total_counts.values()) == 0 and sum(doc_total_counts.values()) > 0:
            for cat in total_counts:
                total_counts[cat] = doc_total_counts[cat]

        # Legend & statistics footer for all 10 psychiatric categories
        legend_html = f"""
        <div style="margin-top: 15px; padding-top: 12px; border-top: 1px solid {t.get('border', '#DFE5ED')}; font-size: 12px;">
            <div style="margin-bottom: 8px; color: {t.get('text_sec', '#68778C')}; font-weight: 700;">
                📊 Marcadores Semánticos Clínicos Identificados ({sum(v for k,v in total_counts.items() if k != 'aislamiento')} en total):
            </div>
            <div style="display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px;">
        """
        for cat, info in cls.CLINICAL_MARKERS.items():
            cnt = total_counts[cat]
            icon = info.get("icon", "•")
            legend_html += (
                f'<span style="background-color: {info["color"]}; '
                f'color: {info["text_color"]}; '
                f'padding: 3px 8px; '
                f'border-radius: 6px; '
                f'font-size: 11px; '
                f'font-weight: bold;">{icon} {info["label"]}: {cnt}</span>'
            )

        legend_html += f"""
            </div>
            <div style="color: {t.get('text_sec', '#68778C')}; font-size: 11px;">
                <b>Dinámica de Diálogo:</b> Intervenciones Psiquiatra: {doc_count} &nbsp;|&nbsp; Respuestas Paciente: {pat_count}
            </div>
        </div>
        """

        full_html = "".join(turns_html) + legend_html

        # Generate clinical summary note covering all detected syndromes
        summary_parts = []
        labels_map = {
            "depresion": "depresión/desánimo",
            "ansiedad": "ansiedad/inquietud",
            "estres": "estrés/sobrecarga emocional",
            "bipolar": "indicadores de manía/bipolaridad",
            "psicoticos": "posibles síntomas psicóticos",
            "suicida": "RIESGO SUICIDA/IDEACIÓN",
            "cognitivo": "alteraciones cognitivas/memoria",
            "sueno": "alteraciones del sueño/insomnio",
            "labilidad": "labilidad/cambios emocionales",
            "interpersonal": "dificultades interpersonales/aislamiento"
        }

        for cat, label in labels_map.items():
            cnt = total_counts.get(cat, 0)
            if cnt > 0:
                summary_parts.append(f"{cnt} marcador(es) de {label}")

        critical_flags = []
        if total_counts.get("suicida", 0) > 0:
            critical_flags.append("🚨 ALERTA CRÍTICA: Detección de expresiones vinculadas a ideación o riesgo suicida.")
        if total_counts.get("psicoticos", 0) > 0:
            critical_flags.append("⚠️ ATENCIÓN: Presencia de lenguaje compatible con alteraciones de la percepción o pensamiento.")

        if len(summary_parts) > 0:
            summary = "Análisis de lenguaje (Marcadores detectados): " + ", ".join(summary_parts) + "."
            if critical_flags:
                summary = " ".join(critical_flags) + " " + summary
        else:
            summary = "No se detectaron marcadores verbales explícitos de riesgo o sintomatología en el diálogo."

        return {
            "html_text": full_html,
            "counts": total_counts,
            "summary": summary
        }

    @classmethod
    def analyze_text(cls, text, tokens=None):
        """
        Fallback / legacy parser for plain text without diarization turns.
        """
        counts = {cat: 0 for cat in cls.CLINICAL_MARKERS}
        counts["aislamiento"] = 0

        if not text or len(text.strip()) == 0:
            return {
                "html_text": "<p style='color:#94a3b8; font-style:italic;'>No se detectó diálogo audible en la sesión.</p>",
                "counts": counts,
                "summary": "Sin contenido de diálogo analizable."
            }

        highlighted_text, counts = cls.highlight_segment(text)

        t = tokens or {
            "surface_sec": "#EDF1F6",
            "text_main": "#263449",
            "text_sec": "#68778C",
            "border": "#DFE5ED"
        }

        html_text = f"<div style='color:{t.get('text_main', '#263449')}; line-height: 1.6; font-size:13px;'>{highlighted_text}</div>"

        # Legend
        legend_html = f"<br><div style='border-top: 1px solid {t.get('border', '#DFE5ED')}; padding-top: 10px; display: flex; flex-wrap: wrap; gap: 6px;'>"
        for cat, info in cls.CLINICAL_MARKERS.items():
            legend_html += (
                f'<span style="background-color: {info["color"]}; '
                f'color: {info["text_color"]}; '
                f'padding: 2px 6px; '
                f'border-radius: 4px; '
                f'font-size: 11px; '
                f'font-weight: bold;">{info.get("icon", "•")} {info["label"]} ({counts.get(cat, 0)})</span>'
            )
        legend_html += "</div>"
        html_text += legend_html

        labels_map = {
            "depresion": "depresión/desánimo",
            "ansiedad": "ansiedad/inquietud",
            "estres": "estrés/sobrecarga",
            "bipolar": "manía/bipolaridad",
            "psicoticos": "síntomas psicóticos",
            "suicida": "RIESGO SUICIDA",
            "cognitivo": "alteraciones cognitivas",
            "sueno": "alteraciones del sueño",
            "labilidad": "labilidad emocional",
            "interpersonal": "dificultades interpersonales"
        }

        summary_parts = []
        for cat, label in labels_map.items():
            cnt = counts.get(cat, 0)
            if cnt > 0:
                summary_parts.append(f"{cnt} marcador(es) de {label}")

        if len(summary_parts) > 0:
            summary = "Análisis de lenguaje detectó: " + ", ".join(summary_parts) + "."
        else:
            summary = "No se detectaron marcadores verbales explícitos de riesgo o sintomatología."

        return {
            "html_text": html_text,
            "counts": counts,
            "summary": summary
        }
