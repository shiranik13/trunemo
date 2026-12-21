"""Plain-language documents describing the actual free, international service."""
from django.conf import settings
from django.shortcuts import render
from django.utils.translation import get_language


TERMS = {
    "he": {
        "title": "תנאי שימוש", "intro": "Trunemo הוא שירות חינמי לניהול אירועים, אורחים ורישומי מתנות, הזמין למשתמשים ממדינות שונות. תנאים אלה מסבירים את אופן השימוש בשירות ואת האחריות של המשתמשים והמפעילה.",
        "sections": [
            ("השירות והיקפו", "אפשר ליצור אירועים, לנהל קבוצות אורחים, לתעד מתנות ותשלומים ולייצא מידע ל־Excel. האתר מתעד מידע שהמשתמשים מזינים; הוא אינו סולק תשלומים, מחזיק כספים או מאמת שהעברה כספית התבצעה. תשלומים בפועל נעשים מחוץ לאתר. השירות אינו ייעוץ משפטי, חשבונאי או מיסויי."),
            ("שימוש חינמי ובינלאומי", "השירות מוצע כיום ללא תשלום. זמינותו במדינה מסוימת אינה מבטיחה התאמה לכל דרישה מקומית. יש להשתמש בו בהתאם לדין החל עליכם. שינוי עתידי מהותי בתנאים או במודל השירות יפורסם באופן ברור; לא ייגבה תשלום ללא הסכמה מתאימה."),
            ("חשבון ואבטחת גישה", "יש למסור פרטי חשבון נכונים, לשמור את הסיסמה בסוד ולהימנע משיתוף החשבון. יש להשתמש בשירות רק כאשר מותר לכם לעשות זאת לפי הדין החל, ולקבל הסכמת הורה או אפוטרופוס כאשר היא נדרשת. אין להשתמש בחשבון של אדם אחר ללא הרשאה."),
            ("מידע על אורחים ואנשים אחרים", "יש להזין רק מידע שיש לכם בסיס חוקי והרשאה מתאימה להשתמש בו למטרת ניהול האירוע, ולמסור הודעות נדרשות לאנשים שהמידע נוגע להם. צמצמו את המידע לשמות ולפרטי האירוע הנחוצים. אין לשמור בפרטי האירוע סיסמאות, מספרי כרטיסי אשראי, מסמכי זיהוי או מידע רגיש שאינו דרוש לשירות."),
            ("הנתונים שלכם והייצוא", "הזכויות בתוכן שאתם מזינים נשארות בידיכם או בידי בעלי הזכויות בו. למפעילה ניתנת הרשאה לעבד ולאחסן אותו במידה הנדרשת להפעלת השירות, אבטחתו ותחזוקתו. בדקו את נכונות הנתונים והסכומים ושמרו עותק ייצוא לפי הצורך. קובצי Excel עשויים לכלול שמות וסכומים; שתפו אותם רק עם גורמים מורשים."),
            ("פרטיות ושירותים חיצוניים", "לצורך הפעילות נשמרים פרטי חשבון, רישומי אירועים, אורחים ומתנות, וכן נתונים טכניים הנחוצים לאבטחה. האתר משתמש בעוגיות התחברות ואבטחה ובהעדפות שפה ונגישות. האירוח ומסד הנתונים מופעלים באמצעות ספקים חיצוניים, וגופנים עשויים להיטען מ־Google Fonts. תנאים אלה אינם מחליפים הודעת פרטיות מלאה; יש להשלים את זהות המפעילה, פרטי הקשר והמידע על עיבוד ושמירת נתונים לפני פרסום נוסח סופי."),
            ("שימוש אסור", "אין לנסות לגשת למידע של אחרים, לעקוף הרשאות או הגנות, להעלות תוכן בלתי חוקי, להפר זכויות, להתחזות או להעמיס על השירות באופן הפוגע באחרים. ניתן להגביל גישה לשם מניעת שימוש לרעה, הגנה על משתמשים או קיום חובה חוקית, תוך התחשבות בנסיבות ובדין החל."),
            ("זמינות ושינויים", "השירות נמצא בפיתוח וייתכנו תקלות, הפסקות זמינות ושינויים. אין התחייבות לשירות רציף או לכך שלא יאבד מידע. המפעילה תפעל באופן סביר לתיקון תקלות; מומלץ להחזיק עותק של מידע חיוני ולא להסתמך על האתר כעותק היחיד."),
            ("אחריות וזכויות לפי דין", "בכפוף לדין החל, האחריות לשימוש בנתונים ולבדיקת נכונותם מוטלת גם על המשתמשים. אין בתנאים אלה כדי לפטור מאחריות שאי אפשר להגביל לפי דין או לגרוע מזכויות מחייבות של צרכנים ומשתמשים. מחלוקות ייבחנו בהתאם לדין ולכללי הסמכות החלים, בלי לשלול הגנות מקומיות מחייבות."),
            ("הפסקת שימוש, מחיקה ופניות", "אפשר להפסיק להשתמש בשירות בכל עת. ניתן לערוך ולמחוק רשומות אירוע באמצעות האפשרויות באתר. מחיקה עצמית של החשבון כולו וערוץ פניות ייעודי טרם הושלמו. פרטי הפניות יתווספו בהמשך; אין לראות בחסר זה ויתור על זכויות מחיקה, עיון או תיקון הקבועות בדין."),
        ],
    },
    "en": {
        "title": "Terms of use", "intro": "Trunemo is a free service for organizing events, guests and gift records, available to users in different countries. These terms explain the service and the responsibilities of users and its operator.",
        "sections": [
            ("What the service does", "You can create events, organize guest groups, record gifts and payments, and export information to Excel. Trunemo records information you enter; it does not process payments, hold funds or verify transfers. Actual payments happen outside the website. The service does not provide legal, accounting or tax advice."),
            ("Free and international use", "The service is currently free. Availability in a country does not guarantee suitability for every local requirement. Follow the laws applicable to you. Material future changes to these terms or the service model will be communicated clearly; no charge will be made without appropriate consent."),
            ("Your account", "Provide accurate account details, keep your password private and avoid sharing accounts. Use the service only if permitted under applicable law and obtain parental or guardian consent when required. Do not use someone else's account without permission."),
            ("Other people's information", "Enter information only where you have an appropriate lawful basis and permission for event management, and provide any notices required to the people concerned. Limit records to necessary names and event details. Do not put passwords, card numbers, identity documents or unnecessary sensitive information in event records."),
            ("Your records and exports", "Rights in submitted content remain with you or its rights holders. The operator may process and store it as necessary to operate, secure and maintain the service. Check amounts and record accuracy and keep exports when needed. Excel files may contain names and gift amounts; share them only with authorized recipients."),
            ("Privacy and external services", "The service stores account details, event, guest and gift records, and technical information needed for security. It uses login and security cookies and language/accessibility preferences. External providers operate hosting and database services, and fonts may load from Google Fonts. These terms do not replace a full privacy notice. Operator identity, contact information and data-processing/retention details must be completed before a final notice is published."),
            ("Prohibited use", "Do not access others' data, bypass permissions or protections, submit unlawful content, infringe rights, impersonate others or overload the service. Access may be restricted to prevent abuse, protect users or meet legal duties, taking circumstances and applicable law into account."),
            ("Availability and changes", "The service is under development and may experience errors, downtime and changes. Uninterrupted availability or freedom from data loss is not guaranteed. The operator will take reasonable steps to address problems. Keep a copy of essential records rather than relying on the service as your only copy."),
            ("Responsibility and mandatory rights", "Subject to applicable law, users are also responsible for how they use and verify records. Nothing in these terms excludes liability that cannot lawfully be limited or removes mandatory consumer or user rights. Applicable law and jurisdiction rules govern disputes without excluding mandatory local protections."),
            ("Stopping use, deletion and contact", "You may stop using the service at any time. Event records can be edited and deleted through the website. Self-service account deletion and a dedicated contact channel are not yet available. Contact details will be added later; this does not waive statutory access, correction or deletion rights."),
        ],
    },
    "ru": {
        "title": "Условия использования", "intro": "Trunemo — бесплатный сервис для организации мероприятий, гостей и учёта подарков, доступный пользователям из разных стран. Эти условия описывают сервис и ответственность пользователей и оператора.",
        "sections": [
            ("Возможности сервиса", "Можно создавать мероприятия, группы гостей, записи о подарках и платежах и экспортировать данные в Excel. Сервис хранит введённые сведения, но не обрабатывает платежи, не хранит деньги и не подтверждает переводы. Фактические платежи совершаются вне сайта. Сервис не предоставляет юридических, бухгалтерских или налоговых консультаций."),
            ("Бесплатное международное использование", "Сервис сейчас бесплатный. Доступность в стране не означает соответствия всем местным требованиям. Соблюдайте применимое к вам законодательство. О существенных изменениях условий или модели сервиса будет сообщено ясно; плата не взимается без соответствующего согласия."),
            ("Учётная запись", "Указывайте достоверные сведения, храните пароль в тайне и не передавайте аккаунт другим. Используйте сервис только если это разрешено применимым законом, получив согласие родителя или опекуна, когда оно требуется. Не используйте чужой аккаунт без разрешения."),
            ("Сведения о других людях", "Вносите сведения только при наличии надлежащего законного основания и разрешения для организации мероприятия, предоставляя необходимые уведомления. Ограничивайтесь необходимыми именами и данными мероприятия. Не храните в записях пароли, номера карт, документы личности или ненужные чувствительные сведения."),
            ("Ваши записи и экспорт", "Права на внесённые материалы сохраняются за вами или правообладателями. Оператор может обрабатывать и хранить их в объёме, необходимом для работы, защиты и обслуживания сервиса. Проверяйте суммы и точность записей, сохраняйте нужные выгрузки. Файлы Excel могут содержать имена и суммы; передавайте их только уполномоченным лицам."),
            ("Конфиденциальность и внешние сервисы", "Сервис хранит данные аккаунта, мероприятий, гостей и подарков и технические сведения для безопасности. Используются cookies входа и защиты, языковые настройки и настройки доступности. Хостинг и базу данных обслуживают внешние поставщики; шрифты могут загружаться с Google Fonts. Эти условия не заменяют полное уведомление о конфиденциальности. Сведения об операторе, контактах, обработке и сроках хранения необходимо дополнить до публикации окончательного документа."),
            ("Запрещённое использование", "Запрещены доступ к чужим данным, обход прав и защит, незаконные материалы, нарушение прав, выдача себя за других и перегрузка сервиса. Доступ может быть ограничен для предотвращения злоупотреблений, защиты пользователей и выполнения закона с учётом обстоятельств."),
            ("Доступность и изменения", "Сервис развивается: возможны ошибки, перерывы и изменения. Непрерывная работа и отсутствие потерь данных не гарантируются. Оператор принимает разумные меры для устранения проблем. Храните копии важных сведений, не полагаясь на сервис как на единственное хранилище."),
            ("Ответственность и обязательные права", "В пределах применимого закона пользователи также отвечают за использование и проверку записей. Эти условия не исключают ответственность, которую нельзя ограничить законом, и не отменяют обязательные права потребителей и пользователей. Споры рассматриваются по применимым правилам права и юрисдикции с сохранением обязательных местных гарантий."),
            ("Прекращение использования, удаление и обращения", "Можно прекратить использование в любое время. Записи мероприятий можно редактировать и удалять на сайте. Самостоятельное удаление всего аккаунта и специальный канал обращений пока недоступны. Контакты будут добавлены позже; это не отменяет законные права на доступ, исправление и удаление данных."),
        ],
    },
}

ACCESSIBILITY = {
    "he": {"title": "הצהרת נגישות", "intro": "אנחנו פועלים לשיפור האפשרות להשתמש ב־Trunemo בנוחות, גם באמצעות מקלדת וטכנולוגיות מסייעות. בעמוד זה מתוארות ההתאמות הקיימות ומגבלות הנגישות הידועות.", "sections": [
        ("התאמות קיימות", "האתר כולל קישור דילוג לתוכן, כותרות ומבנה סמנטי, תוויות לשדות, סימון מיקוד למקלדת, תמיכה בעברית מימין לשמאל ותצוגה מותאמת למסכים שונים. בחירת סמלי קבוצה נעשית באמצעות כפתורי בחירה בעלי תיאור טקסטואלי, והאיורים עצמם דקורטיביים."),
        ("מקלדת, הגדלה ותנועה", "אפשר לעבור בין רכיבים עם Tab ו־Shift+Tab, להפעיל קישורים עם Enter ולבחור אפשרויות באמצעות המקשים המתאימים. אפשר להגדיל את התצוגה באמצעות הדפדפן. העדפת הפחתת תנועה של מערכת ההפעלה מכובדת; ניתן להפחית תנועה גם באמצעות התאמות התצוגה בחשבון שלי."),
        ("מעמד הבדיקה ומגבלות ידועות", "יעד העבודה הוא שיפור הנגישות ברוח WCAG 2.2 ברמה AA. לא נערכה בדיקת תאימות מקצועית מלאה ולא ניתנת כאן הצהרה על עמידה מלאה בתקן. רכיב בחירת התאריך, מסכי האדמין, חלק מהטבלאות וקובצי Excel דורשים בדיקות נוספות עם קוראי מסך, מקלדת והגדלה. אפשר להקליד תאריך ידנית במקום לבחור אותו בלוח השנה."),
        ("פניות נגישות", "ערוץ פניות ייעודי טרם הוגדר ופרטיו יתווספו בהמשך. זהו פער שצריך להשלים בהצהרה לפני פרסום נוסח סופי. בעת דיווח עתידי כדאי לציין את כתובת העמוד, הפעולה שניסיתם לבצע, הדפדפן והטכנולוגיה המסייעת, בלי לצרף סיסמאות או מידע אישי של אורחים."),
    ]},
    "en": {"title": "Accessibility statement", "intro": "We are working to make Trunemo easier to use with keyboards and assistive technology. This page describes existing features and known accessibility limitations.", "sections": [
        ("Existing features", "The site includes a skip link, semantic headings and structure, field labels, visible keyboard focus, Hebrew right-to-left support and responsive layouts. Group avatars are selected with text-labelled radio controls; the illustrations themselves are decorative."),
        ("Keyboard, zoom and motion", "Use Tab and Shift+Tab to move between controls, Enter to activate links, and the appropriate keys to select options. Browser zoom can enlarge the interface. The operating system's reduced-motion preference is respected; you can also request less motion in My account."),
        ("Assessment status and known limitations", "Our improvement target follows WCAG 2.2 Level AA. A complete professional conformance assessment has not been performed, and full compliance is not claimed. The date picker, administrator screens, some tables and Excel exports need further screen-reader, keyboard and zoom testing. Dates can be typed manually instead of using the calendar."),
        ("Accessibility feedback", "A dedicated contact channel has not yet been configured and will be added later. This remains a gap to complete before a final statement is published. When reporting an issue, include the page address, attempted action, browser and assistive technology, without passwords or guests' personal information."),
    ]},
    "ru": {"title": "Заявление о доступности", "intro": "Мы работаем над удобством Trunemo для пользователей клавиатуры и вспомогательных технологий. Здесь описаны существующие возможности и известные ограничения доступности.", "sections": [
        ("Существующие возможности", "На сайте есть ссылка перехода к содержимому, смысловая структура и заголовки, подписи полей, видимый фокус клавиатуры, поддержка иврита справа налево и адаптивная вёрстка. Аватары групп выбираются переключателями с текстовыми описаниями; сами иллюстрации декоративные."),
        ("Клавиатура, масштаб и анимация", "Tab и Shift+Tab перемещают фокус, Enter открывает ссылки, а соответствующие клавиши выбирают варианты. Интерфейс можно увеличить средствами браузера. Системная настройка уменьшения движения учитывается; дополнительно сократить движение можно в настройках аккаунта."),
        ("Статус проверки и известные ограничения", "Цель улучшений — ориентироваться на WCAG 2.2 уровня AA. Полная профессиональная оценка соответствия не проводилась; полное соответствие не заявляется. Календарь, административные страницы, некоторые таблицы и Excel-файлы требуют дополнительной проверки с экранным диктором, клавиатурой и масштабированием. Дату можно ввести вручную вместо использования календаря."),
        ("Обратная связь", "Специальный канал обращений пока не настроен; контакты будут добавлены позже. Этот пробел нужно устранить до публикации окончательного заявления. При сообщении о проблеме укажите страницу, действие, браузер и вспомогательную технологию, не отправляя пароли или личные сведения гостей."),
    ]},
}


def document(request, kind="terms"):
    language = (get_language() or "en").split("-")[0]
    pages = ACCESSIBILITY if kind == "accessibility" else TERMS
    return render(request, "legal_document.html", {
        "document": pages.get(language, pages["en"]), "is_accessibility": kind == "accessibility",
        "operator_name": settings.TRUNEMO_OPERATOR_NAME,
        "contact_email": settings.TRUNEMO_CONTACT_EMAIL,
    })
