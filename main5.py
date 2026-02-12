import streamlit as st

# Настройка страницы
st.set_page_config(page_title="Подбор УЗИП ВОЛЬТ-СПБ", layout="centered", page_icon="⚡")

# Инициализация session state
if 'current_question' not in st.session_state:
    st.session_state.current_question = 1
if 'answers' not in st.session_state:
    st.session_state.answers = {}
if 'completed' not in st.session_state:
    st.session_state.completed = False

# Функции для навигации
def next_question(answer_key, answer_value):
    """Сохранить ответ и перейти к следующему вопросу"""
    st.session_state.answers[answer_key] = answer_value
    st.session_state.current_question += 1
    st.rerun()

def prev_question():
    """Вернуться к предыдущему вопросу"""
    if st.session_state.current_question > 1:
        st.session_state.current_question -= 1
        st.rerun()

def restart():
    """Начать заново"""
    st.session_state.current_question = 1
    st.session_state.answers = {}
    st.session_state.completed = False
    st.rerun()

def determine_next_question(current):
    """Определяет следующий вопрос на основе ответов"""
    answers = st.session_state.answers
    
    # Логика пропуска вопросов
    if current == 3:
        # Вопрос 3 (риск удара) показываем только если есть ВЛ и нет молниезащиты
        if answers.get('has_overhead_line') == "Нет" or answers.get('has_lightning_protection') == "Да":
            return 4
    
    if current == 7:
        # Вопрос 7 (наличие PE) только для TT
        if answers.get('grounding_system') != "TT":
            return 8
    
    if current == 8:
        # Вопрос 8 (удаленность PEN) только для TN-S
        if answers.get('grounding_system') != "TN-S":
            return 9
    
    if current == 12:
        # Вопрос 12 (расстояние до РЩ) только если есть РЩ
        if answers.get('has_intermediate_panel') == "Нет":
            return 13
    
    if current == 13:
        # Вопрос 13 (фазы в РЩ) только если есть РЩ
        if answers.get('has_intermediate_panel') == "Нет":
            return 14
    
    return current + 1

# Функции для расчета
def get_polarity_suffix(grounding_system, phases, has_pe, pen_distance):
    """Определяет суффикс полюсности для артикула"""
    if grounding_system == "TT":
        if phases in ["Однофазная", "Однофазное"]:
            return "11" if has_pe else "1"
        else:
            return "31" if has_pe else "3"
    elif grounding_system == "TN-C":
        return "1" if phases in ["Однофазная", "Однофазное"] else "3"
    elif grounding_system == "TN-S":
        if pen_distance == "Более 100 м":
            return "11" if phases in ["Однофазная", "Однофазное"] else "31"
        else:
            return "2" if phases in ["Однофазная", "Однофазное"] else "4"
    return "1"

def generate_article(stage_class, uc, current, polarity, dry_contact):
    """Формирует артикул УЗИП"""
    if stage_class == "I":
        device_type = "Р"
        class_code = "1"
    elif stage_class == "I+II":
        device_type = "В"
        class_code = "12"
    elif stage_class == "I+II+III":
        device_type = "К"
        class_code = "123"
    elif stage_class == "II":
        device_type = "В"
        class_code = "2"
    elif stage_class == "II+III":
        device_type = "К"
        class_code = "23"
    elif stage_class == "III":
        device_type = "К"
        class_code = "3"
    else:
        device_type = "В"
        class_code = "12"
    
    article = f"ВОЛЬТ-УЗИП-Н-{device_type}-{class_code}-{uc}-{current}-{polarity}"
    if dry_contact:
        article += "-С"
    return article

def calculate_results():
    """Выполняет расчет УЗИП на основе ответов"""
    a = st.session_state.answers
    
    # Определение базового класса
    if a.get('has_lightning_protection') == "Да":
        base_stage1_class = "I"
    elif a.get('has_overhead_line') == "Да" and a.get('has_direct_strike_risk') == "Да":
        base_stage1_class = "I"
    else:
        base_stage1_class = "I+II"
    
    stages_config = []
    is_sensitive = a.get('equipment_category', '').startswith("Категория I")
    total_distance = a.get('total_distance', 15.0)
    has_intermediate_panel = a.get('has_intermediate_panel') == "Да"
    distance_to_rshch = a.get('distance_to_rshch', 0)
    distance_from_rshch = total_distance - distance_to_rshch if has_intermediate_panel else 0
    
    phases_grshch = a.get('phases_grshch', 'Трехфазная')
    phases_rshch = a.get('phases_rshch', phases_grshch)
    phases_equipment = a.get('phases_equipment', 'Однофазное')
    
    # Конфигурация ступеней
    if total_distance < 5:
        if is_sensitive:
            stages_config.append({
                'stage': 1,
                'class': 'I+II+III',
                'location': 'ГРЩ/ВРУ (ввод в здание)',
                'reason': f'Оборудование на расстоянии {total_distance}м < 5м, категория I',
                'phases': phases_equipment
            })
        else:
            stages_config.append({
                'stage': 1,
                'class': base_stage1_class,
                'location': 'ГРЩ/ВРУ (ввод в здание)',
                'reason': f'Оборудование на расстоянии {total_distance}м < 5м',
                'phases': phases_equipment
            })
    
    elif 5 <= total_distance <= 10:
        stages_config.append({
            'stage': 1,
            'class': base_stage1_class,
            'location': 'ГРЩ/ВРУ (ввод в здание)',
            'reason': 'Первая ступень защиты на вводе',
            'phases': phases_grshch
        })
    
    elif has_intermediate_panel:
        stages_config.append({
            'stage': 1,
            'class': base_stage1_class,
            'location': 'ГРЩ/ВРУ (ввод в здание)',
            'reason': 'Первая ступень защиты от внешних импульсов',
            'phases': phases_grshch
        })
        
        if distance_to_rshch >= 10:
            if distance_from_rshch < 5:
                if is_sensitive:
                    stages_config.append({
                        'stage': 2,
                        'class': 'II+III',
                        'location': 'РЩ/ЩУЗИП (внутри здания)',
                        'reason': f'РЩ на расстоянии {distance_from_rshch:.1f}м от оборудования',
                        'phases': phases_equipment
                    })
                else:
                    stages_config.append({
                        'stage': 2,
                        'class': 'II',
                        'location': 'РЩ/ЩУЗИП (внутри здания)',
                        'reason': 'Вторая ступень защиты',
                        'phases': phases_rshch
                    })
            
            elif 5 <= distance_from_rshch < 10:
                if is_sensitive:
                    stages_config.append({
                        'stage': 2,
                        'class': 'II+III',
                        'location': 'РЩ/ЩУЗИП (внутри здания)',
                        'reason': f'РЩ на расстоянии {distance_from_rshch:.1f}м',
                        'phases': phases_rshch
                    })
                else:
                    stages_config.append({
                        'stage': 2,
                        'class': 'II',
                        'location': 'РЩ/ЩУЗИП (внутри здания)',
                        'reason': 'Вторая ступень защиты',
                        'phases': phases_rshch
                    })
            
            else:
                stages_config.append({
                    'stage': 2,
                    'class': 'II',
                    'location': 'РЩ/ЩУЗИП (внутри здания)',
                    'reason': 'Вторая ступень защиты',
                    'phases': phases_rshch
                })
                
                if is_sensitive:
                    stages_config.append({
                        'stage': 3,
                        'class': 'III',
                        'location': 'Вблизи оборудования (≤5м)',
                        'reason': f'Оборудование на расстоянии {distance_from_rshch:.1f}м от РЩ',
                        'phases': phases_equipment
                    })
    
    else:
        stages_config.append({
            'stage': 1,
            'class': base_stage1_class,
            'location': 'ГРЩ/ВРУ (ввод в здание)',
            'reason': 'Первая ступень защиты',
            'phases': phases_grshch
        })
        
        if is_sensitive and total_distance > 10:
            stages_config.append({
                'stage': 2,
                'class': 'III',
                'location': 'Вблизи оборудования (≤5м)',
                'reason': f'Чувствительное оборудование на расстоянии {total_distance}м',
                'phases': phases_equipment
            })
    
    return stages_config

# Заголовок приложения
st.title("⚡ Подбор УЗИП ВОЛЬТ-СПБ")
st.markdown("### Пошаговый алгоритм выбора")

# Прогресс-бар
total_questions = 15
progress = min(st.session_state.current_question / total_questions, 1.0)
st.progress(progress)
st.caption(f"Вопрос {min(st.session_state.current_question, total_questions)} из {total_questions}")

st.markdown("---")

# ========== ВОПРОСЫ ==========

current = st.session_state.current_question
answers = st.session_state.answers

# Вопрос 1
if current == 1:
    st.header("🏢 Внешняя молниезащита")
    st.info("Первый этап оценки: наличие системы молниезащиты на объекте")
    
    answer = st.radio(
        "**Есть ли внешняя молниезащита у объекта?**",
        ["Да", "Нет"],
        index=0 if answers.get('has_lightning_protection') == "Да" else 1,
        help="Молниеприемники, токоотводы, заземление"
    )
    
    col1, col2 = st.columns([1, 1])
    with col2:
        if st.button("Далее →", type="primary", use_container_width=True):
            next_question('has_lightning_protection', answer)

# Вопрос 2
elif current == 2:
    st.header("🔌 Тип ввода электропитания")
    st.info("Определение способа подключения к сети")
    
    answer = st.radio(
        "**Ввод выполнен воздушной линией (ВЛ) до 0.4 кВ?**",
        ["Да", "Нет"],
        index=0 if answers.get('has_overhead_line') == "Да" else 1,
        help="Воздушная линия увеличивает риск грозовых импульсов"
    )
    
    col1, col2 = st.columns([1, 1])
    with col1:
        if st.button("← Назад", use_container_width=True):
            prev_question()
    with col2:
        if st.button("Далее →", type="primary", use_container_width=True):
            next_question('has_overhead_line', answer)

# Вопрос 3
elif current == 3:
    st.header("⚡ Риск прямого удара молнии")
    st.info("Оценка вероятности прямого удара в воздушную линию")
    
    # Показываем этот вопрос только если есть ВЛ и нет молниезащиты
    if answers.get('has_overhead_line') == "Да" and answers.get('has_lightning_protection') == "Нет":
        answer = st.radio(
            "**Есть ли риск прямого удара молнии в линию?**",
            ["Да", "Нет"],
            index=0 if answers.get('has_direct_strike_risk') == "Да" else 1,
            help="Зависит от местоположения, окружения, грозовой активности"
        )
        
        col1, col2 = st.columns([1, 1])
        with col1:
            if st.button("← Назад", use_container_width=True):
                prev_question()
        with col2:
            if st.button("Далее →", type="primary", use_container_width=True):
                next_question('has_direct_strike_risk', answer)
    else:
        # Автоматически определяем ответ и пропускаем
        if answers.get('has_lightning_protection') == "Да":
            st.session_state.answers['has_direct_strike_risk'] = "Да"
        else:
            st.session_state.answers['has_direct_strike_risk'] = "Нет"
        st.session_state.current_question = determine_next_question(current)
        st.rerun()

# Вопрос 4
elif current == 4:
    st.header("🔧 Система заземления")
    st.info("Конфигурация нулевых проводников в электроустановке")
    
    answer = st.selectbox(
        "**Тип системы заземления:**",
        ["TN-C", "TN-S", "TT", "IT"],
        index=["TN-C", "TN-S", "TT", "IT"].index(answers.get('grounding_system', 'TN-C')),
        help="TN-C: объединенный PEN | TN-S: раздельные N и PE | TT: независимое | IT: изолированная"
    )
    
    if answer == "IT":
        st.warning("⚠️ Для IT-систем требуется индивидуальный подбор и Uc ≥ 440В")
    
    col1, col2 = st.columns([1, 1])
    with col1:
        if st.button("← Назад", use_container_width=True):
            prev_question()
    with col2:
        if st.button("Далее →", type="primary", use_container_width=True):
            next_question('grounding_system', answer)

# Вопрос 5
elif current == 5:
    st.header("🔌 Количество фаз на вводе")
    st.info("Конфигурация сети в главном распределительном щите")
    
    answer = st.radio(
        "**Количество фаз на вводе (ГРЩ):**",
        ["Однофазная", "Трехфазная"],
        index=1 if answers.get('phases_grshch') == "Трехфазная" else 0
    )
    
    col1, col2 = st.columns([1, 1])
    with col1:
        if st.button("← Назад", use_container_width=True):
            prev_question()
    with col2:
        if st.button("Далее →", type="primary", use_container_width=True):
            next_question('phases_grshch', answer)

# Вопрос 6
elif current == 6:
    st.header("⚡ Напряжение сети")
    st.info("Выбор зависит от уровня временных перенапряжений")
    
    answer = st.selectbox(
        "**Максимальное длительное рабочее напряжение (Uc):**",
        ["275 В (стандарт)", "320 В (повышенное)", "385 В (высокое)"],
        index=["275 В (стандарт)", "320 В (повышенное)", "385 В (высокое)"].index(
            answers.get('uc_voltage', '275 В (стандарт)')
        ),
        help="275В для УВС<1.1Un | 320В для 1.1Un<УВС<1.4Un | 385В для УВС>1.4Un"
    )
    
    col1, col2 = st.columns([1, 1])
    with col1:
        if st.button("← Назад", use_container_width=True):
            prev_question()
    with col2:
        if st.button("Далее →", type="primary", use_container_width=True):
            next_question('uc_voltage', answer)

# Вопрос 7
elif current == 7:
    grounding = answers.get('grounding_system')
    
    if grounding == "TT":
        st.header("🔌 Защитный проводник")
        st.info("Для системы TT: наличие PE на вводе")
        
        answer = st.radio(
            "**Наличие нулевого защитного проводника (PE) в точке ввода:**",
            ["Да", "Нет"],
            index=0 if answers.get('has_pe') else 1
        )
        
        col1, col2 = st.columns([1, 1])
        with col1:
            if st.button("← Назад", use_container_width=True):
                prev_question()
        with col2:
            if st.button("Далее →", type="primary", use_container_width=True):
                next_question('has_pe', answer == "Да")
    else:
        # Для других систем пропускаем
        st.session_state.answers['has_pe'] = True
        st.session_state.current_question = determine_next_question(current)
        st.rerun()

# Вопрос 8
elif current == 8:
    grounding = answers.get('grounding_system')
    
    if grounding == "TN-S":
        st.header("📏 Точка разделения PEN")
        st.info("Для системы TN-S: расстояние до разделения на N и PE")
        
        answer = st.radio(
            "**Удаленность точки разделения PEN на PE и N от точки монтажа УЗИП:**",
            ["Менее 100 м", "Более 100 м"],
            index=0 if answers.get('pen_distance') == "Менее 100 м" else 1
        )
        
        col1, col2 = st.columns([1, 1])
        with col1:
            if st.button("← Назад", use_container_width=True):
                prev_question()
        with col2:
            if st.button("Далее →", type="primary", use_container_width=True):
                next_question('pen_distance', answer)
    else:
        # Для других систем пропускаем
        st.session_state.answers['pen_distance'] = "Менее 100 м"
        st.session_state.current_question = determine_next_question(current)
        st.rerun()

# Вопрос 9
elif current == 9:
    st.header("🎯 Категория оборудования")
    st.info("Определение требований к уровню защиты")
    
    answer = st.radio(
        "**Категория стойкости защищаемого оборудования:**",
        ["Категория I (чувствительное)", "Категория II/III/IV (обычное)"],
        index=0 if answers.get('equipment_category', '').startswith("Категория I") else 1,
        help="Категория I: высокочувствительное оборудование, требует низкого Up"
    )
    
    col1, col2 = st.columns([1, 1])
    with col1:
        if st.button("← Назад", use_container_width=True):
            prev_question()
    with col2:
        if st.button("Далее →", type="primary", use_container_width=True):
            next_question('equipment_category', answer)

# Вопрос 10
elif current == 10:
    st.header("📏 Расстояние до оборудования")
    st.info("Общее расстояние по кабельной линии от ГРЩ")
    
    answer = st.number_input(
        "**Общее расстояние от ГРЩ до защищаемого оборудования (м):**",
        min_value=0.0,
        max_value=500.0,
        value=answers.get('total_distance', 15.0),
        step=1.0,
        help="Полное расстояние по кабелю от главного щита до оборудования"
    )
    
    col1, col2 = st.columns([1, 1])
    with col1:
        if st.button("← Назад", use_container_width=True):
            prev_question()
    with col2:
        if st.button("Далее →", type="primary", use_container_width=True):
            next_question('total_distance', answer)

# Вопрос 11
elif current == 11:
    st.header("📦 Промежуточный щит")
    st.info("Наличие распределительного щита между ГРЩ и оборудованием")
    
    answer = st.radio(
        "**Есть ли промежуточный распределительный щит (РЩ)?**",
        ["Нет", "Да"],
        index=1 if answers.get('has_intermediate_panel') == "Да" else 0,
        help="РЩ позволяет организовать каскадную защиту"
    )
    
    col1, col2 = st.columns([1, 1])
    with col1:
        if st.button("← Назад", use_container_width=True):
            prev_question()
    with col2:
        if st.button("Далее →", type="primary", use_container_width=True):
            next_question('has_intermediate_panel', answer)

# Вопрос 12
elif current == 12:
    if answers.get('has_intermediate_panel') == "Да":
        st.header("📏 Расстояние до РЩ")
        st.info("Расположение промежуточного щита")
        
        total_dist = answers.get('total_distance', 15.0)
        
        answer = st.number_input(
            "**Расстояние от ГРЩ до РЩ (м):**",
            min_value=0.0,
            max_value=total_dist,
            value=min(answers.get('distance_to_rshch', 10.0), total_dist),
            step=1.0,
            help="Минимум 10м для эффективной работы каскада"
        )
        
        if answer < 10:
            st.warning("⚠️ Расстояние менее 10м - промежуточная ступень может быть неэффективна")
        
        st.info(f"📐 Расстояние от РЩ до оборудования: {total_dist - answer:.1f} м")
        
        col1, col2 = st.columns([1, 1])
        with col1:
            if st.button("← Назад", use_container_width=True):
                prev_question()
        with col2:
            if st.button("Далее →", type="primary", use_container_width=True):
                next_question('distance_to_rshch', answer)
    else:
        st.session_state.answers['distance_to_rshch'] = 0
        st.session_state.current_question = determine_next_question(current)
        st.rerun()

# Вопрос 13
elif current == 13:
    if answers.get('has_intermediate_panel') == "Да":
        st.header("🔌 Фазность в РЩ")
        st.info("Количество фаз в промежуточном щите")
        
        answer = st.radio(
            "**Количество фаз в РЩ:**",
            ["Трехфазная", "Однофазная"],
            index=0 if answers.get('phases_rshch', 'Трехфазная') == "Трехфазная" else 1,
            help="Может отличаться от фазности ввода"
        )
        
        col1, col2 = st.columns([1, 1])
        with col1:
            if st.button("← Назад", use_container_width=True):
                prev_question()
        with col2:
            if st.button("Далее →", type="primary", use_container_width=True):
                next_question('phases_rshch', answer)
    else:
        st.session_state.answers['phases_rshch'] = answers.get('phases_grshch', 'Трехфазная')
        st.session_state.current_question = determine_next_question(current)
        st.rerun()

# Вопрос 14
elif current == 14:
    st.header("🔌 Фазность оборудования")
    st.info("Количество фаз защищаемого оборудования")
    
    answer = st.radio(
        "**Количество фаз у защищаемого оборудования:**",
        ["Однофазное", "Трехфазное"],
        index=0 if answers.get('phases_equipment') == "Однофазное" else 1,
        help="Может отличаться от фазности ввода"
    )
    
    phases_grshch = answers.get('phases_grshch', 'Трехфазная')
    if phases_grshch == "Однофазная" and answer == "Трехфазное":
        st.error("⚠️ Невозможно: ввод однофазный, а оборудование трехфазное!")
    
    col1, col2 = st.columns([1, 1])
    with col1:
        if st.button("← Назад", use_container_width=True):
            prev_question()
    with col2:
        if st.button("Далее →", type="primary", use_container_width=True):
            next_question('phases_equipment', answer)

# Вопрос 15
elif current == 15:
    st.header("🔧 Дополнительные опции")
    st.info("Функция удаленного мониторинга состояния УЗИП")
    
    answer = st.checkbox(
        "**Требуется удаленный контроль (сухой контакт)?**",
        value=answers.get('dry_contact', False),
        help="Позволяет подключить УЗИП к системе мониторинга"
    )
    
    col1, col2 = st.columns([1, 1])
    with col1:
        if st.button("← Назад", use_container_width=True):
            prev_question()
    with col2:
        if st.button("🔍 Выполнить подбор", type="primary", use_container_width=True):
            st.session_state.answers['dry_contact'] = answer
            st.session_state.completed = True
            st.session_state.current_question = 16
            st.rerun()

# ========== РЕЗУЛЬТАТЫ ==========
elif current >= 16 and st.session_state.completed:
    st.success("## ✅ Расчет выполнен!")
    st.markdown("---")
    
    # Выполняем расчет
    stages_config = calculate_results()
    a = st.session_state.answers
    
    st.header("📊 Результаты подбора УЗИП")
    
    # Вывод каждой ступени
    for stage_info in stages_config:
        stage_num = stage_info['stage']
        stage_class = stage_info['class']
        location = stage_info['location']
        reason = stage_info['reason']
        stage_phases = stage_info['phases']
        
        # Подбор тока
        if stage_class in ["I", "I+II", "I+II+III"]:
            current_val = "25.0" if stage_class == "I" else "12.5"
        elif stage_class in ["II", "II+III"]:
            current_val = "20.0"
        else:
            current_val = "5.0"
        
        # Определение полюсности
        uc = int(a.get('uc_voltage', '275 В').split()[0])
        polarity = get_polarity_suffix(
            a.get('grounding_system'),
            stage_phases,
            a.get('has_pe', True),
            a.get('pen_distance', 'Менее 100 м')
        )
        
        # Формирование артикула
        article = generate_article(
            stage_class,
            uc,
            current_val,
            polarity,
            a.get('dry_contact', False)
        )
        
        phase_indicator = "🔌 3ф" if stage_phases in ["Трехфазная", "Трехфазное"] else "🔌 1ф"
        
        st.success(f"### ✅ Ступень {stage_num}: {location} {phase_indicator}")
        st.markdown(f"**Класс испытаний:** {stage_class}")
        st.markdown(f"**Артикул:** `{article}`")
        st.markdown(f"**Обоснование:** {reason}")
        
        with st.expander(f"📋 Подробные характеристики ступени {stage_num}"):
            st.write(f"- Максимальное длительное рабочее напряжение (Uc): {uc} В")
            st.write(f"- Разрядный ток: {current_val} кА")
            st.write(f"- Система заземления: {a.get('grounding_system')}")
            st.write(f"- Количество фаз: {stage_phases}")
            st.write(f"- Полюсность: {polarity}")
            if a.get('dry_contact'):
                st.write("- Сухой контакт для удаленного контроля: Да")
        
        st.markdown("---")
    
    # Итоговая таблица
    st.header("📝 Спецификация")
    
    table_data = {
        "№": [],
        "Артикул": [],
        "Класс": [],
        "Место установки": []
    }
    
    for stage_info in stages_config:
        stage_class = stage_info['class']
        stage_phases = stage_info['phases']
        
        if stage_class in ["I", "I+II", "I+II+III"]:
            current_val = "25.0" if stage_class == "I" else "12.5"
        elif stage_class in ["II", "II+III"]:
            current_val = "20.0"
        else:
            current_val = "5.0"
        
        uc = int(a.get('uc_voltage', '275 В').split()[0])
        polarity = get_polarity_suffix(
            a.get('grounding_system'),
            stage_phases,
            a.get('has_pe', True),
            a.get('pen_distance', 'Менее 100 м')
        )
        article = generate_article(stage_class, uc, current_val, polarity, a.get('dry_contact', False))
        
        table_data["№"].append(stage_info['stage'])
        table_data["Артикул"].append(article)
        table_data["Класс"].append(stage_class)
        table_data["Место установки"].append(stage_info['location'])
    
    st.table(table_data)
    
    # Кнопки действий
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 Начать заново", use_container_width=True):
            restart()
    with col2:
        if st.button("📄 Экспорт в PDF", use_container_width=True, disabled=True):
            st.info("Функция в разработке")

# Боковая панель
with st.sidebar:
    st.image("https://via.placeholder.com/150x50/0066cc/ffffff?text=VOLT-SPB", use_container_width=True)
    
    st.markdown("### 📋 О программе")
    st.info("""
    Пошаговый подбор УЗИП  
    согласно алгоритму ВОЛЬТ-СПБ
    
    **Стандарты:**
    - ГОСТ IEC 61643-11-2013
    - ГОСТ IEC 61643-12-2022
    """)
    
    if st.session_state.completed:
        st.success("✅ Расчет завершен")
    else:
        st.info(f"📍 Вопрос {current} из 15")
    
    st.markdown("---")
    
    if st.button("🔄 Начать сначала", use_container_width=True):
        restart()
    
    st.markdown("---")
    st.markdown("### Контакты")
    st.markdown("""
    📧 info@volt-spb.ru  
    🌐 www.volt-spb.ru  
    📞 +7 (812) 123-45-67
    """)
    
    st.caption("© 2025 ООО «ВОЛЬТ-СПБ»")
