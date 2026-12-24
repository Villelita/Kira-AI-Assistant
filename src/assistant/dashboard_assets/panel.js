"use strict";

const strings = {
  es: {
    brand: "Kira", tasks: "Tareas", local: "Panel local",
    overviewTitle: "Vista general", overviewTab: "Resumen", overviewTabs: "Secciones de la vista general",
    diagnosticsCheck: "Comprobar motores locales", diagnosticsRun: "Ejecutar pruebas",
    diagnosticsChecking: "Comprobando los requisitos locales…", diagnosticsTesting: "Probando los motores con muestras sintéticas…",
    diagnosticsReady: "Ejecuta las pruebas para verificar que los motores detectados responden.",
    diagnosticsEmpty: "No se detectaron motores para probar.",
    diagnosticsDone: "Pruebas locales terminadas.", diagnosticsBusy: "Hay otro motor en uso. Inténtalo cuando termine.",
    diagnosticsChat: "Chat", diagnosticsTranscription: "Transcripción", diagnosticsSynthesis: "Síntesis de voz", diagnosticsOcr: "Lectura de imágenes",
    diagnosticsAvailable: "Requisitos detectados", diagnosticsUnavailable: "No disponible",
    diagnosticsPassed: "Prueba superada", diagnosticsFailed: "La prueba falló", diagnosticsTimeout: "Tiempo agotado",
    voiceTitle: "Transcripción por voz", voiceLabel: "Voz local", voiceIdle: "En espera",
    voicePrompt: "Graba una frase para verla en texto.", voiceStart: "Grabar voz", voiceListening: "Grabando",
    voiceLive: "Transcripción en vivo", voicePartial: "Texto parcial",
    voiceLiveClosed: "La sesión de voz en vivo terminó. Graba otra vez para continuar.",
    voiceCancelled: "Se canceló la transcripción.",
    voicePreparing: "Preparando micrófono", voicePermission: "Si el navegador te lo pide, permite el acceso al micrófono.",
    voiceLimit: "Pulsa detener al terminar. Límite de {number} segundos.", voiceFinish: "Detener y transcribir",
    voiceProcessing: "Transcribiendo", voiceProcessingHelp: "Procesando la grabación en este equipo.",
    voiceResponse: "Transcripción", voiceRestart: "Grabar otra vez", voiceError: "No se completó la transcripción",
    voiceDenied: "El acceso al micrófono está bloqueado. Revisa los permisos de este sitio en tu navegador.",
    voiceDevice: "No pude usar el micrófono. Revisa que esté conectado y disponible.",
    voiceBrowser: "Abre el panel local en Edge o Chrome para grabar.",
    voiceUnavailable: "Falta el motor de voz local o su modelo. Ejecuta scripts/setup-whisper.ps1.",
    voiceAudio: "No pude leer el formato de la grabación. Inténtalo otra vez.",
    voiceTooShort: "La grabación fue demasiado corta. Prueba con una frase completa.",
    voiceNoSpeech: "No detecté voz. Acércate al micrófono y vuelve a grabar.",
    voiceBusy: "El modelo local está ocupado. Espera a que termine la operación.",
    voiceTimeout: "El modelo tardó demasiado. Prueba con una frase más corta.",
    voiceFailed: "El motor local no pudo transcribir la grabación. Inténtalo otra vez.",
    voiceReview: "Revisar para enviar", chatTab: "Chat", chatHelp: "La conversación se conserva en esta pestaña.",
    chatReset: "Nueva conversación", chatLog: "Conversación local", chatDraft: "Tu mensaje",
    chatPlaceholder: "Escribe tu mensaje o revisa la transcripción.", chatSend: "Enviar", chatSendListen: "Enviar y escuchar",
    chatUser: "Tú", chatAssistant: "Asistente", chatGenerating: "Generando respuesta en este equipo…",
    chatStop: "Detener", chatStopping: "Deteniendo la respuesta…", chatCancelled: "Respuesta detenida. Puedes editar o reenviar tu mensaje.",
    chatPartial: "Respuesta parcial",
    chatAudioFinishing: "Terminando el audio de la respuesta…",
    chatDraftExists: "Ya tienes un borrador. Envíalo o vacía el campo para cargar el texto.",
    webHelp: "Pega un enlace HTTPS de Python Docs o MDN, o escribe «Busca en mis documentos» seguido de una consulta.",
    webExtract: "Resumen con fragmentos de la página", webOpenSource: "Abrir fuente",
    webLoading: "Leyendo la página pública…", webReady: "Resumen listo.",
    webInvalid: "Pega un enlace HTTPS directo sin parámetros de consulta.",
    webSourceBlocked: "Las fuentes aprobadas son docs.python.org y developer.mozilla.org por HTTPS.",
    webBusy: "Ya se está leyendo otra página. Intenta de nuevo cuando termine.",
    webTimeout: "La página tardó demasiado en responder. Puedes reintentar.",
    webRedirect: "La página redirige a otra dirección. Usa el enlace directo de la página final.",
    webTooLarge: "La página supera el límite de 1 MiB.", webFormat: "Usa un enlace directo a una página HTML.",
    webNoText: "La página no tiene suficientes fragmentos de texto para el resumen.",
    webUnavailable: "No pude leer la página. Revisa el enlace o vuelve a intentarlo.",
    documentsHeading: "Coincidencias en tus documentos", documentsLoading: "Buscando en tus documentos indexados…",
    documentsReady: "Coincidencias listas.", documentsEmpty: "No encontré coincidencias. Prueba con otras palabras.",
    documentsInvalid: "Escribe una consulta de hasta 512 caracteres después de «Busca en mis documentos».",
    documentsNoIndex: "Aún no hay un índice local. Agrega un documento con el comando index add.",
    documentsBusy: "Ya hay una búsqueda en curso. Inténtalo cuando termine.",
    documentsTimeout: "La búsqueda tardó demasiado. Puedes reintentar.",
    documentsUnavailable: "No pude consultar el índice local. Revisa que esté disponible o vuelve a intentarlo.",
    reminderHeading: "Recordatorio local", reminderLabel: "Qué recordar", reminderWhen: "Fecha y hora local",
    reminderReview: "Revisar", reminderSave: "Confirmar recordatorio", reminderEdit: "Editar",
    reminderClarify: "Revisa el texto y elige una fecha y hora antes de continuar.",
    reminderMeridiem: "Indica si es a. m. o p. m. en el selector de hora.",
    reminderText: "Escribe el recordatorio en hasta 240 caracteres.",
    reminderDate: "Elige una fecha y hora local válidas que correspondan a un solo instante.",
    reminderPast: "Elige una hora futura.", reminderConfirmation: "Confirma el recordatorio para guardarlo.",
    reminderReviewExpired: "La revisión venció o cambió. Revisa el recordatorio otra vez.",
    reminderSaved: "Recordatorio guardado.", reminderAlreadySaved: "El recordatorio ya estaba guardado.",
    appointmentHeading: "Borrador de cita", appointmentScope: "Vista previa local",
    appointmentLabel: "Título de la cita", appointmentDateLabel: "Fecha", appointmentTimeLabel: "Hora de inicio",
    appointmentDurationLabel: "Duración en minutos", appointmentStarts: "Inicio", appointmentEnds: "Fin",
    appointmentLength: "Duración", appointmentTimezone: "Zona horaria", appointmentDiscard: "Descartar borrador",
    appointmentDownload: "Descargar cita", appointmentDownloadFailed: "No se pudo exportar la cita. Revisa el título y las fechas.",
    appointmentMeridiem: "Aclara si la hora es a. m. o p. m. en el campo de inicio.",
    appointmentAlternatives: "Elige una sola fecha, hora y duración para la cita.",
    appointmentTitle: "Escribe un título de hasta 240 caracteres.",
    appointmentDate: "Elige una fecha válida para la cita.",
    appointmentTime: "Elige una fecha y hora local válidas que correspondan a un solo instante.",
    appointmentPast: "Elige una hora de inicio futura.",
    appointmentDuration: "Indica una duración de 1 a 1,440 minutos.",
    chatVoiceBusy: "Termina o cancela la grabación antes de enviar.",
    chatInvalid: "Escribe un mensaje de hasta 1500 caracteres.",
    chatContext: "El mensaje supera el contexto del modelo. Acórtalo e inténtalo de nuevo.",
    chatUnavailable: "Falta el motor de chat o su modelo. Ejecuta scripts/setup-llama.ps1.",
    chatBusy: "El modelo local está ocupado. El borrador sigue listo para reenviar.",
    chatFailed: "No pude generar una respuesta. Conservé tu borrador para que puedas reintentar.",
    speechListen: "Escuchar", speechStop: "Detener audio", speechLanguage: "Idioma de voz",
    speechLoading: "Preparando audio en este equipo…", speechPlaying: "Reproduciendo audio",
    speechInvalid: "El texto es demasiado largo o el idioma no está disponible. Prueba con una respuesta más corta.",
    speechUnavailable: "Falta el modelo de voz o su motor. Consulta la sección de síntesis del README.",
    speechBusy: "El modelo local está ocupado. Espera a que termine la operación e inténtalo otra vez.",
    speechTimeout: "La síntesis tardó demasiado. Prueba con una respuesta más corta.",
    speechFailed: "No pude generar o reproducir el audio. Inténtalo otra vez.",
    imageTab: "Imagen", imageFile: "Archivo de imagen", imageFileHelp: "PNG o JPG de hasta 5 MiB.",
    imageCapture: "Capturar ventana o pestaña", imageDiscard: "Descartar captura", imagePreview: "Vista previa de la captura",
    imageCaptureChoosing: "Elige una ventana o pestaña en el navegador.",
    imageCaptureReady: "Revisa la captura antes de leerla o hacer una pregunta.",
    imageCaptureCancelled: "Captura cancelada o permiso denegado.",
    imageCaptureSurface: "Elige una ventana o pestaña para continuar.",
    imageCaptureUnavailable: "La captura requiere Edge o Chrome de escritorio. También puedes cargar un archivo.",
    imageCaptureFailed: "No pude obtener una imagen de esa ventana o pestaña. Inténtalo otra vez.",
    imageLanguage: "Idioma del texto", imageRead: "Leer imagen", imageText: "Texto extraído", imageReview: "Abrir en Chat",
    imageLoading: "Leyendo la imagen en este equipo…", imageFound: "Puedes corregir el texto antes de abrirlo en Chat.",
    imageInvalid: "No pude abrir esa imagen. Usa un PNG o JPG válido.",
    imageTooLarge: "El archivo supera 5 MiB. Reduce su tamaño o recorta la imagen.",
    imageDimensions: "La imagen supera las dimensiones permitidas. Reduce su resolución o recórtala.",
    imageNoText: "No encontré texto legible. Prueba con una imagen más nítida.",
    imageTextLimit: "La imagen contiene demasiado texto. Recorta la parte que quieres leer.",
    imageUnavailable: "Windows no tiene disponible el reconocimiento para el idioma elegido.",
    imageTimeout: "La lectura tardó demasiado. Prueba con una imagen más pequeña.",
    imageBusy: "Kira está usando el motor local. Espera a que termine e inténtalo otra vez.",
    imageFailed: "No pude leer el texto de la imagen. Inténtalo otra vez.",
    imageFilePreview: "Vista previa del archivo", imageQuestion: "Pregunta sobre la imagen",
    imageQuestionPlaceholder: "Ej. ¿Qué utensilio está junto a la taza?",
    imageAsk: "Preguntar sobre la imagen", imageStop: "Cancelar análisis", imageVisionAnswer: "Respuesta visual",
    imageVisionHelp: "Experimental. Contrasta la respuesta con la imagen, sobre todo si contiene cifras.",
    imageVisionLoading: "Analizando la imagen en este equipo. Puede tardar unos segundos…",
    imageVisionStopping: "Cancelando el análisis…", imageVisionCancelled: "Análisis cancelado.",
    imageQuestionInvalid: "Escribe una pregunta de hasta 400 caracteres.",
    imageVisionUnavailable: "El modelo visual local todavía no está disponible.",
    imageVisionTimeout: "El análisis tardó demasiado. Intenta otra vez.",
    imageVisionFailed: "No pude analizar la imagen. Intenta otra vez.",
    newTask: "Nueva tarea", open: "Pendientes", overdue: "Vencidas", completed: "Completadas", focus: "Por atender",
    openBadge: "Pendiente", overdueBadge: "Vencida", completedBadge: "Completada",
    allTasks: "Ver tareas", latestMail: "Último correo",
    openGmail: "Abrir Gmail", tasksHelp: "Organiza y completa las tareas guardadas en este equipo.", refresh: "Actualizar",
    taskList: "Lista de tareas", filterTasks: "Filtrar tareas", active: "Activas", all: "Todas", title: "Título",
    titleHint: "Ej. Revisar el informe", optionalDate: "Fecha límite (opcional)", addTask: "Crear tarea", complete: "Completar",
    loading: "Cargando…", noActive: "No tienes tareas activas.", noFilter: "No hay tareas para este filtro.",
    noDate: "Sin fecha", taskAdded: "Tarea creada.", taskCompleted: "Tarea completada.",
    gmailHelp: "Elige un correo para ver su resumen y las tareas sugeridas.", connect: "Conectar Gmail", disconnect: "Desconectar",
    recent: "Correos recientes", review: "Vista previa del correo", gmailStart: "Conecta tu cuenta para listar los correos recientes.",
    gmailEmpty: "No hay correos recientes en la bandeja.", gmailPick: "Selecciona un correo de la lista.",
    gmailConsent: "Confirma el acceso de lectura en la ventana de Google.", noSubject: "Sin asunto", noSender: "Remitente desconocido",
    summary: "Resumen con evidencia", suggestions: "Tareas sugeridas", noSummary: "No hay extractos para resumir.",
    moreSuggestions: "Se muestran las primeras {number} sugerencias.",
    noSuggestions: "No encontré tareas sugeridas en este correo.", line: "Línea {number}", lines: "Líneas {number}",
    html: "Los números de línea corresponden al texto extraído del HTML.", noBody: "Este correo no tiene texto disponible para analizar.",
    reviewDates: "Revisa las fechas o cambios en las líneas {number}.", owner: "Responsable", pendingDate: "Fecha por confirmar",
    confirmSave: "Guardar tarea", confirmHelp: "Revisa el título y el plazo antes de guardar.", cancel: "Cancelar", save: "Guardar tarea",
    saved: "Tarea guardada.", alreadySaved: "Esta tarea ya estaba guardada.",
    session: "La sesión del panel expiró. Abre el lanzador para iniciar otra sesión.",
    origin: "Abre el panel desde su lanzador local.", taskTitle: "Escribe un título de hasta 240 caracteres.",
    taskDate: "Revisa la fecha y hora de la tarea.", taskMissing: "No encontré esa tarea. Actualiza la lista.",
    gmailConfig: "No encontré la configuración local de Gmail. Revisa el archivo de cliente del proyecto.",
    gmailUnavailable: "No pude acceder a Gmail. Vuelve a conectar tu cuenta e inténtalo otra vez.",
    gmailBusy: "Ya hay una operación de Gmail en curso. Espera a que termine.",
    gmailMessageMissing: "El correo ya no está en la lista. Actualiza Gmail.", gmailBody: "No pude leer el contenido de este correo.",
    gmailReviewExpired: "Vuelve a seleccionar el correo y revisa la sugerencia antes de guardarla.",
    gmailConfirmation: "Confirma el guardado para continuar.", gmailSuggestionMissing: "No encontré esa sugerencia en el correo.",
    gmailReplyOpen: "Responder", gmailReplyTitle: "Responder por Gmail", gmailReplyBody: "Mensaje",
    gmailReplyHelp: "Google puede pedir permiso de envío al revisar. Después confirmarás el correo exacto.",
    gmailReplyCheck: "Revisa este correo antes de enviarlo", gmailReplyFrom: "De", gmailReplyTo: "Para", gmailReplySubject: "Asunto",
    gmailReplyClose: "Cancelar", gmailReplyDismiss: "Cerrar", gmailReplyEdit: "Editar",
    gmailReplyReview: "Revisar envío", gmailReplySend: "Confirmar y enviar",
    gmailReplyChecking: "Preparando la vista previa. Si Google abre una ventana, revisa el permiso de envío.",
    gmailReplySending: "Enviando a Gmail…", gmailReplySent: "Gmail aceptó el correo.",
    gmailSendBody: "Escribe un mensaje de hasta 4,000 caracteres.",
    gmailSendAccount: "La cuenta autorizada para enviar debe coincidir con la bandeja abierta en Kira.",
    gmailSendIneligible: "Este correo no admite una respuesta directa de Kira.",
    gmailSendExpired: "La confirmación venció o cambió. Vuelve a revisar el correo.",
    gmailSendConfirm: "Confirma el envío desde la vista previa.",
    gmailSendPermission: "Google no concedió o rechazó el permiso de envío. Vuelve a revisar el correo para autorizarlo.",
    gmailSendRejected: "Gmail rechazó el envío. Revisa los datos antes de intentarlo de nuevo.",
    gmailSendUnknown: "No se pudo confirmar el envío. Revisa Enviados en Gmail antes de volver a responder a este correo.",
    gmailSendAlready: "Gmail ya aceptó esta misma respuesta. Puedes buscarla en Enviados.",
    calendarTab: "Calendario", calendarHelp: "Calendario principal · Solo lectura",
    callTab: "Llamadas", callHelp: "Prueba llamadas locales con contactos ficticios y la voz de Kira.",
    callDirection: "Dirección", callInbound: "Entrante", callOutbound: "Saliente", callScenario: "Escenario",
    callStart: "Simular entrante", callReviewTitle: "Revisar llamada saliente", callContact: "Contacto", callPurpose: "Motivo",
    callCancel: "Cancelar", callConfirm: "Confirmar marcado simulado", callPreparing: "Preparando audio y transcripción local…",
    callPlayback: "Audio de la llamada simulada", callTranscript: "Transcripción", callSummary: "Resumen", callTasks: "Tareas sugeridas",
    callGranted: "Consentimiento otorgado", callDeclined: "Consentimiento rechazado", callWithdrawn: "Consentimiento retirado",
    callUnauthorized: "Contacto no autorizado", callDisconnected: "Llamada interrumpida", callDuplicates: "Eventos duplicados",
    callNoConsent: "Sin consentimiento", callAnswered: "Contesta y acepta", callNoAnswer: "No contesta",
    callCompleted: "Simulación completada", callCancelled: "Se canceló antes de marcar.",
    callInvalid: "Elige un escenario de prueba válido.", callConfirmation: "Confirma el marcado desde la vista previa.",
    callReviewExpired: "La confirmación venció o ya se usó. Revisa la llamada otra vez.",
    callEngineBusy: "El motor local está ocupado. Espera a que termine y vuelve a intentarlo.",
    callAudioFailed: "Kira no pudo generar o transcribir el audio local. Comprueba los motores en Resumen.",
    callTaskSave: "Guardar en Tareas", callTaskConfirmation: "Confirma el guardado desde la vista previa.",
    callTaskReviewExpired: "La sugerencia ya no está disponible. Vuelve a simular la llamada.",
    callTaskMissing: "Elige una sugerencia de la llamada.", callTextDeadline: "El plazo del guion se guardará como texto.",
    callHistoryTitle: "Historial de llamadas simuladas", callHistoryEmpty: "Aún no hay llamadas en el historial.",
    callHistoryAllDirections: "Entrantes y salientes", callHistoryAllConsent: "Cualquier estado",
    callHistoryWithTasks: "Con tareas guardadas", callHistoryNoMatches: "No hay llamadas que coincidan con los filtros.",
    callHistoryMore: "Ver anteriores", callHistoryRetry: "Volver a cargar", callHistoryError: "No se pudo cargar el historial.",
    callHistoryConsent: "Consentimiento", callConsentNotRequested: "No se solicitó", callConsentUnknown: "No se pudo verificar",
    callHistoryTasks: "Tareas guardadas", callHistoryNoTasks: "Ninguna tarea guardada", callHistoryReused: "Ya existía",
    callHistoryAudioFailed: "Error de audio",
    callMetricsExport: "Exportar métricas (CSV)", callMetricsReady: "Llamadas en el CSV · {number}",
    callMetricsEmpty: "No hay llamadas para exportar.", callMetricsFailed: "No se pudo preparar el CSV.",
    calendarConnect: "Conectar Google Calendar", calendarAgenda: "Agenda",
    calendarToday: "Hoy", calendarWeek: "Esta semana", calendarAllDay: "Todo el día",
    calendarStart: "Conecta Google Calendar para ver tu agenda.",
    calendarReady: "Elige un periodo para consultar tu agenda.", calendarEmpty: "No hay eventos en este periodo.",
    calendarConsent: "Autoriza la lectura de Calendar en la ventana de Google.",
    calendarUntitled: "Evento sin título", calendarPartial: "La lista está incompleta. Consulta Google Calendar para ver todos los eventos.",
    calendarConfig: "Falta el archivo local del cliente de Google.",
    calendarClientUnavailable: "Falta el componente de conexión con Google.",
    calendarAuth: "No pude completar la autorización de Google Calendar. Revisa el permiso y vuelve a conectar.",
    calendarAccess: "Google rechazó la consulta. Revisa que la API de Google Calendar esté habilitada y que hayas autorizado su lectura.",
    calendarDisconnected: "Conecta Google Calendar para consultar el periodo.",
    calendarExpired: "La sesión de Calendar terminó. Vuelve a conectar.",
    calendarBusy: "Ya hay una consulta de calendario en curso.",
    calendarLimited: "Google limitó las consultas de Calendar. Intenta más tarde.",
    calendarInvalid: "El periodo del calendario no es válido.", calendarUnavailable: "No pude consultar Google Calendar. Intenta otra vez.",
    invalidRequest: "No pude procesar esa solicitud.", localError: "Ocurrió un error local. Inténtalo otra vez.",
    network: "No pude conectar con el panel. Revisa que el lanzador siga abierto.",
  },
  en: {
    brand: "Kira", tasks: "Tasks", local: "Local dashboard",
    overviewTitle: "At a glance", overviewTab: "Overview", overviewTabs: "Overview sections",
    diagnosticsCheck: "Check local engines", diagnosticsRun: "Run tests",
    diagnosticsChecking: "Checking local prerequisites…", diagnosticsTesting: "Testing engines with synthetic samples…",
    diagnosticsReady: "Run the tests to verify that the detected engines respond.",
    diagnosticsEmpty: "No engines were detected for testing.",
    diagnosticsDone: "Local tests finished.", diagnosticsBusy: "An engine is in use. Try again when it finishes.",
    diagnosticsChat: "Chat", diagnosticsTranscription: "Transcription", diagnosticsSynthesis: "Speech synthesis", diagnosticsOcr: "Image OCR",
    diagnosticsAvailable: "Prerequisites detected", diagnosticsUnavailable: "Unavailable",
    diagnosticsPassed: "Test passed", diagnosticsFailed: "Test failed", diagnosticsTimeout: "Timed out",
    voiceTitle: "Speech transcription", voiceLabel: "Local voice", voiceIdle: "Standing by",
    voicePrompt: "Record a phrase to see it as text.", voiceStart: "Record voice", voiceListening: "Recording",
    voiceLive: "Live transcription", voicePartial: "Partial text",
    voiceLiveClosed: "The live voice session ended. Record again to continue.",
    voiceCancelled: "Transcription canceled.",
    voicePreparing: "Preparing your microphone", voicePermission: "Allow microphone access if your browser asks.",
    voiceLimit: "Press stop when you finish. Limit of {number} seconds.", voiceFinish: "Stop and transcribe",
    voiceProcessing: "Transcribing", voiceProcessingHelp: "Processing the recording on this computer.",
    voiceResponse: "Transcript", voiceRestart: "Record again", voiceError: "Transcription did not finish",
    voiceDenied: "Microphone access is blocked. Review this site’s permissions in your browser.",
    voiceDevice: "Could not use your microphone. Check that it’s connected and available.",
    voiceBrowser: "Open the local dashboard in Edge or Chrome to record.",
    voiceUnavailable: "The local speech engine or model is missing. Run scripts/setup-whisper.ps1.",
    voiceAudio: "Could not read the recording format. Try again.",
    voiceTooShort: "The recording was too short. Try a full sentence.",
    voiceNoSpeech: "No speech was detected. Move closer to your microphone and try again.",
    voiceBusy: "The local model is busy. Wait for the current operation to finish.",
    voiceTimeout: "The model took too long. Try a shorter phrase.",
    voiceFailed: "The local engine could not transcribe the recording. Try again.",
    voiceReview: "Review before sending", chatTab: "Chat", chatHelp: "The conversation stays in this tab.",
    chatReset: "New conversation", chatLog: "Local conversation", chatDraft: "Your message",
    chatPlaceholder: "Write your message or review the transcript.", chatSend: "Send", chatSendListen: "Send and listen",
    chatUser: "You", chatAssistant: "Assistant", chatGenerating: "Generating a reply on this computer…",
    chatStop: "Stop", chatStopping: "Stopping the reply…", chatCancelled: "Reply stopped. You can edit or resend your message.",
    chatPartial: "Partial reply",
    chatAudioFinishing: "Finishing the reply audio…",
    chatDraftExists: "You already have a draft. Send it or clear the field to load the text.",
    webHelp: "Paste an HTTPS link from Python Docs or MDN, or type “Search my documents for” followed by a query.",
    webExtract: "Summary with excerpts from the page", webOpenSource: "Open source",
    webLoading: "Reading the public page…", webReady: "Summary ready.",
    webInvalid: "Paste a direct HTTPS link without query parameters.",
    webSourceBlocked: "The approved sources are docs.python.org and developer.mozilla.org over HTTPS.",
    webBusy: "Another page is being read. Try again when it finishes.",
    webTimeout: "The page took too long to respond. You can try again.",
    webRedirect: "The page redirects elsewhere. Use the direct link to the final page.",
    webTooLarge: "The page exceeds the 1 MiB limit.", webFormat: "Use a direct link to an HTML page.",
    webNoText: "The page has too little text to extract a summary.",
    webUnavailable: "The page could not be read. Check the link or try again.",
    documentsHeading: "Matches in your documents", documentsLoading: "Searching your indexed documents…",
    documentsReady: "Matches ready.", documentsEmpty: "No matches found. Try different words.",
    documentsInvalid: "Enter a query of up to 512 characters after “Search my documents for”.",
    documentsNoIndex: "There is no local index yet. Add a document with the index add command.",
    documentsBusy: "A search is already in progress. Try again when it finishes.",
    documentsTimeout: "The search took too long. You can try again.",
    documentsUnavailable: "The local index could not be read. Check that it is available or try again.",
    reminderHeading: "Local reminder", reminderLabel: "What to remember", reminderWhen: "Local date and time",
    reminderReview: "Review", reminderSave: "Confirm reminder", reminderEdit: "Edit",
    reminderClarify: "Review the text and choose a date and time to continue.",
    reminderMeridiem: "Choose a.m. or p.m. in the time field.",
    reminderText: "Enter a reminder of up to 240 characters.",
    reminderDate: "Choose a valid local date and time that refers to one instant.",
    reminderPast: "Choose a future time.", reminderConfirmation: "Confirm the reminder to save it.",
    reminderReviewExpired: "The review expired or changed. Review the reminder again.",
    reminderSaved: "Reminder saved.", reminderAlreadySaved: "The reminder was already saved.",
    appointmentHeading: "Appointment draft", appointmentScope: "Local preview",
    appointmentLabel: "Appointment title", appointmentDateLabel: "Date", appointmentTimeLabel: "Start time",
    appointmentDurationLabel: "Duration in minutes", appointmentStarts: "Starts", appointmentEnds: "Ends",
    appointmentLength: "Duration", appointmentTimezone: "Time zone", appointmentDiscard: "Discard draft",
    appointmentDownload: "Download appointment", appointmentDownloadFailed: "Could not export the appointment. Check its title and dates.",
    appointmentMeridiem: "Choose a.m. or p.m. in the start time field.",
    appointmentAlternatives: "Choose one date, time, and duration for the appointment.",
    appointmentTitle: "Enter a title of up to 240 characters.",
    appointmentDate: "Choose a valid date for the appointment.",
    appointmentTime: "Choose a valid local date and time that refers to one instant.",
    appointmentPast: "Choose a future start time.",
    appointmentDuration: "Enter a duration of 1 to 1,440 minutes.",
    chatVoiceBusy: "Finish or cancel the recording before sending.",
    chatInvalid: "Enter a message of up to 1,500 characters.",
    chatContext: "The message exceeds the model’s context. Shorten it and try again.",
    chatUnavailable: "The local chat engine or model is missing. Run scripts/setup-llama.ps1.",
    chatBusy: "The local model is busy. Your draft is ready to resend.",
    chatFailed: "Could not generate a reply. Your draft is ready to retry.",
    speechListen: "Listen", speechStop: "Stop audio", speechLanguage: "Speech language",
    speechLoading: "Preparing audio on this computer…", speechPlaying: "Playing audio",
    speechInvalid: "The text is too long or the language is unavailable. Try a shorter reply.",
    speechUnavailable: "The speech model or engine is missing. See the speech synthesis section in the README.",
    speechBusy: "The local model is busy. Wait for the current operation to finish and try again.",
    speechTimeout: "Speech synthesis took too long. Try a shorter reply.",
    speechFailed: "Could not generate or play the audio. Try again.",
    imageTab: "Image", imageFile: "Image file", imageFileHelp: "PNG or JPG up to 5 MiB.",
    imageCapture: "Capture window or tab", imageDiscard: "Discard capture", imagePreview: "Capture preview",
    imageCaptureChoosing: "Choose a window or tab in the browser.",
    imageCaptureReady: "Review the capture before reading it or asking a question.",
    imageCaptureCancelled: "Capture canceled or permission denied.",
    imageCaptureSurface: "Choose a window or tab to continue.",
    imageCaptureUnavailable: "Capture requires desktop Edge or Chrome. You can also upload a file.",
    imageCaptureFailed: "Could not get an image of that window or tab. Try again.",
    imageLanguage: "Text language", imageRead: "Read image", imageText: "Extracted text", imageReview: "Open in Chat",
    imageLoading: "Reading the image on this computer…", imageFound: "You can edit the text before opening it in Chat.",
    imageInvalid: "Could not open that image. Use a valid PNG or JPG.",
    imageTooLarge: "The file exceeds 5 MiB. Reduce its size or crop the image.",
    imageDimensions: "The image exceeds the dimension limit. Reduce its resolution or crop it.",
    imageNoText: "No readable text was found. Try a clearer image.",
    imageTextLimit: "The image contains too much text. Crop the area you want to read.",
    imageUnavailable: "Windows does not have recognition available for the selected language.",
    imageTimeout: "Reading the image took too long. Try a smaller image.",
    imageBusy: "Kira is using the local engine. Wait for the current operation to finish and try again.",
    imageFailed: "Could not read the text in the image. Try again.",
    imageFilePreview: "Image file preview", imageQuestion: "Question about the image",
    imageQuestionPlaceholder: "E.g. What utensil is next to the cup?",
    imageAsk: "Ask about the image", imageStop: "Cancel analysis", imageVisionAnswer: "Visual answer",
    imageVisionHelp: "Experimental. Compare the answer with the image, especially if it includes numbers.",
    imageVisionLoading: "Analyzing the image on this computer. This can take a moment…",
    imageVisionStopping: "Canceling analysis…", imageVisionCancelled: "Analysis canceled.",
    imageQuestionInvalid: "Enter a question up to 400 characters long.",
    imageVisionUnavailable: "The local vision model is unavailable.",
    imageVisionTimeout: "Image analysis took too long. Try again.",
    imageVisionFailed: "Could not analyze the image. Try again.",
    newTask: "New task", open: "Pending", overdue: "Overdue", completed: "Completed", focus: "Needs attention",
    openBadge: "Pending", overdueBadge: "Overdue", completedBadge: "Completed",
    allTasks: "View tasks", latestMail: "Latest email",
    openGmail: "Open Gmail", tasksHelp: "Organize and complete the tasks saved on this computer.", refresh: "Refresh",
    taskList: "Task list", filterTasks: "Filter tasks", active: "Active", all: "All", title: "Title",
    titleHint: "E.g. Review the report", optionalDate: "Due date (optional)", addTask: "Create task", complete: "Complete",
    loading: "Loading…", noActive: "You have no active tasks.", noFilter: "There are no tasks matching this filter.",
    noDate: "No due date", taskAdded: "Task created.", taskCompleted: "Task completed.",
    gmailHelp: "Choose an email to see its summary and suggested tasks.", connect: "Connect Gmail", disconnect: "Disconnect",
    recent: "Recent email", review: "Email preview", gmailStart: "Connect your account to list recent email.",
    gmailEmpty: "There are no recent inbox messages.", gmailPick: "Select an email from the list.",
    gmailConsent: "Approve read access in the Google window.", noSubject: "No subject", noSender: "Unknown sender",
    summary: "Summary with evidence", suggestions: "Suggested tasks", noSummary: "There are no excerpts to summarize.",
    moreSuggestions: "Showing the first {number} suggestions.",
    noSuggestions: "No tasks were suggested for this email.", line: "Line {number}", lines: "Lines {number}",
    html: "Line numbers refer to text extracted from HTML.", noBody: "This email has no text available for analysis.",
    reviewDates: "Check the dates or changes on lines {number}.", owner: "Owner", pendingDate: "Due date to confirm",
    confirmSave: "Save task", confirmHelp: "Review the title and due date before saving.", cancel: "Cancel", save: "Save task",
    saved: "Task saved.", alreadySaved: "This task was already saved.",
    session: "The dashboard session expired. Open the launcher to start a new session.",
    origin: "Open the dashboard from its local launcher.", taskTitle: "Enter a title of up to 240 characters.",
    taskDate: "Check the task’s date and time.", taskMissing: "That task was not found. Refresh the list.",
    gmailConfig: "The local Gmail configuration is missing. Check the project’s client file.",
    gmailUnavailable: "Could not reach Gmail. Reconnect your account and try again.",
    gmailBusy: "A Gmail operation is already in progress. Wait for it to finish.",
    gmailMessageMissing: "That email is no longer in the list. Refresh Gmail.", gmailBody: "Could not read this email’s contents.",
    gmailReviewExpired: "Select the email again and review the suggestion before saving.",
    gmailConfirmation: "Confirm the save to continue.", gmailSuggestionMissing: "That suggestion was not found in the email.",
    gmailReplyOpen: "Reply", gmailReplyTitle: "Reply through Gmail", gmailReplyBody: "Message",
    gmailReplyHelp: "Google may request send access during review. You will then confirm the exact email.",
    gmailReplyCheck: "Review this email before sending", gmailReplyFrom: "From", gmailReplyTo: "To", gmailReplySubject: "Subject",
    gmailReplyClose: "Cancel", gmailReplyDismiss: "Close", gmailReplyEdit: "Edit",
    gmailReplyReview: "Review email", gmailReplySend: "Confirm and send",
    gmailReplyChecking: "Preparing the preview. If Google opens a window, review the send permission.",
    gmailReplySending: "Sending to Gmail…", gmailReplySent: "Gmail accepted the email.",
    gmailSendBody: "Enter a message of up to 4,000 characters.",
    gmailSendAccount: "The account authorized to send must match the inbox open in Kira.",
    gmailSendIneligible: "Kira cannot send a direct reply to this email.",
    gmailSendExpired: "The confirmation expired or changed. Review the email again.",
    gmailSendConfirm: "Confirm the send from the preview.",
    gmailSendPermission: "Google did not grant or rejected the send permission. Review the email again to authorize it.",
    gmailSendRejected: "Gmail rejected the send. Review the details before trying again.",
    gmailSendUnknown: "The send could not be confirmed. Check Sent in Gmail before replying to this email again.",
    gmailSendAlready: "Gmail already accepted this exact reply. Look for it in Sent.",
    calendarTab: "Calendar", calendarHelp: "Primary calendar · Read only",
    callTab: "Calls", callHelp: "Try local calls with fictitious contacts and Kira's voice.",
    callDirection: "Direction", callInbound: "Inbound", callOutbound: "Outbound", callScenario: "Scenario",
    callStart: "Simulate inbound call", callReviewTitle: "Review outbound call", callContact: "Contact", callPurpose: "Purpose",
    callCancel: "Cancel", callConfirm: "Confirm simulated dial", callPreparing: "Preparing local audio and transcription…",
    callPlayback: "Simulated call audio", callTranscript: "Transcript", callSummary: "Summary", callTasks: "Suggested tasks",
    callGranted: "Consent granted", callDeclined: "Consent declined", callWithdrawn: "Consent withdrawn",
    callUnauthorized: "Unauthorized contact", callDisconnected: "Call interrupted", callDuplicates: "Duplicate events",
    callNoConsent: "No consent", callAnswered: "Answers and grants consent", callNoAnswer: "No answer",
    callCompleted: "Simulation completed", callCancelled: "Canceled before dialing.",
    callInvalid: "Choose a valid test scenario.", callConfirmation: "Confirm the dial from the preview.",
    callReviewExpired: "This confirmation expired or was already used. Review the call again.",
    callEngineBusy: "The local engine is busy. Wait for it to finish and try again.",
    callAudioFailed: "Kira could not generate or transcribe local audio. Check the engines in Overview.",
    callTaskSave: "Save to Tasks", callTaskConfirmation: "Confirm the save from the preview.",
    callTaskReviewExpired: "This suggestion is no longer available. Run the call again.",
    callTaskMissing: "Choose a suggestion from the call.", callTextDeadline: "The scripted deadline will be saved as text.",
    callHistoryTitle: "Simulated call history", callHistoryEmpty: "There are no calls in the history yet.",
    callHistoryAllDirections: "Inbound and outbound", callHistoryAllConsent: "Any status",
    callHistoryWithTasks: "With saved tasks", callHistoryNoMatches: "No calls match these filters.",
    callHistoryMore: "Show older calls", callHistoryRetry: "Reload", callHistoryError: "The call history could not be loaded.",
    callHistoryConsent: "Consent", callConsentNotRequested: "Not requested", callConsentUnknown: "Could not verify",
    callHistoryTasks: "Saved tasks", callHistoryNoTasks: "No saved tasks", callHistoryReused: "Already existed",
    callHistoryAudioFailed: "Audio error",
    callMetricsExport: "Export metrics (CSV)", callMetricsReady: "Calls in the CSV · {number}",
    callMetricsEmpty: "There are no calls to export.", callMetricsFailed: "The CSV could not be prepared.",
    calendarConnect: "Connect Google Calendar", calendarAgenda: "Agenda",
    calendarToday: "Today", calendarWeek: "This week", calendarAllDay: "All day",
    calendarStart: "Connect Google Calendar to see your agenda.",
    calendarReady: "Choose a period to view your agenda.", calendarEmpty: "There are no events in this period.",
    calendarConsent: "Approve Calendar read access in the Google window.",
    calendarUntitled: "Untitled event", calendarPartial: "The list is incomplete. Open Google Calendar to see all events.",
    calendarConfig: "The local Google client file is missing.",
    calendarClientUnavailable: "The Google connection component is missing.",
    calendarAuth: "Could not authorize Google Calendar. Check the permission and reconnect.",
    calendarAccess: "Google denied the request. Check that the Google Calendar API is enabled and read access was granted.",
    calendarDisconnected: "Connect Google Calendar to view this period.",
    calendarExpired: "The Calendar session ended. Reconnect your account.",
    calendarBusy: "A calendar request is already in progress.",
    calendarLimited: "Google is limiting Calendar requests. Try again later.",
    calendarInvalid: "The calendar period is invalid.", calendarUnavailable: "Could not reach Google Calendar. Try again.",
    invalidRequest: "Could not process that request.", localError: "A local error occurred. Try again.",
    network: "Could not reach the dashboard. Check that the launcher is still running.",
  },
};

const byId = (id) => document.getElementById(id);
const textNodes = document.querySelectorAll("[data-text]");
const tabs = [...document.querySelectorAll("[data-view]")];
const dialog = byId("save-dialog");
const reminderDialog = byId("reminder-dialog");
const appointmentDialog = byId("appointment-dialog");
const callDialog = byId("call-confirm-dialog");
const callScenarios = {
  inbound: { granted: "callGranted", declined: "callDeclined", withdrawn: "callWithdrawn", unauthorized: "callUnauthorized",
    disconnected: "callDisconnected", duplicates: "callDuplicates", "no-consent": "callNoConsent" },
  outbound: { answered: "callAnswered", "no-answer": "callNoAnswer", declined: "callDeclined" },
};
const callOutcomes = {
  completed: "callCompleted", declined: "callDeclined", withdrawn: "callWithdrawn", unauthorized: "callUnauthorized",
  disconnected: "callDisconnected", ended_without_consent: "callNoConsent", no_answer: "callNoAnswer",
  audio_failed: "callHistoryAudioFailed",
};
const callConsents = {
  granted: "callGranted", declined: "callDeclined", withdrawn: "callWithdrawn", not_granted: "callNoConsent",
  not_requested: "callConsentNotRequested", unknown: "callConsentUnknown",
};
const maxImageBytes = 5 * 1024 * 1024;
const maxImageSide = 4096;
const maxImagePixels = 12_000_000;
const voicePartialSeconds = 2.5;
const voiceStages = {
  idle: { status: "voiceIdle", caption: "voicePrompt", action: "voiceStart" },
  requesting: { status: "voicePreparing", caption: "voicePermission", action: "voiceStart" },
  listening: { status: "voiceListening", caption: "voiceLimit", action: "voiceFinish" },
  transcribing: { status: "voiceProcessing", caption: "voiceProcessingHelp", action: "voiceFinish" },
  response: { status: "voiceResponse", action: "voiceRestart" },
  error: { status: "voiceError", action: "voiceRestart" },
};

function readStorage(store, key) {
  try { return window[store].getItem(key); } catch { return null; }
}

function writeStorage(store, key, value) {
  try { window[store].setItem(key, value); } catch { /* The current page still works. */ }
}

const initialKey = location.hash.slice(1);
if (/^[A-Za-z0-9_-]{43}$/.test(initialKey)) {
  writeStorage("sessionStorage", "assistant-session", initialKey);
  history.replaceState(null, "", location.pathname);
}
const sessionKey = /^[A-Za-z0-9_-]{43}$/.test(initialKey)
  ? initialKey : readStorage("sessionStorage", "assistant-session");
let language = readStorage("localStorage", "assistant-language") === "en" ? "en" : "es";

const state = {
  view: "home", voiceStage: "idle", voiceError: null, transcript: null, capture: null,
  chatTurns: [], chatRun: null, chatStatus: null, chatPreview: "", chatAudio: null,
  chatImported: false, chatToolBusy: false, reminder: null, appointment: null,
  speech: null, speechLanguage: null, speechStatus: null,
  imageBusy: false, imageReady: false, imageStatus: null, imageLanguage: null,
  imageCapture: null, imageSnapshot: null, imageFileUrl: null,
  imageRun: null, imageVisionStatus: null,
  diagnostics: { engines: null, busy: false, status: null, error: false },
  tasks: [], loadingTasks: true, taskError: null, taskBusy: false,
  gmail: { connected: false, messages: [] }, gmailBusy: false, review: null, selected: null, gmailReply: null,
  calendar: { connected: false, busy: false, statusChecked: false, period: "today", window: null, events: [] },
  calls: { busy: false, review: null, result: null, audioUrl: null },
  callHistory: { calls: [], next: null, pending: null, loaded: false, failed: false },
  callMetrics: { pending: null, status: null, count: 0 },
  confirmation: null, saving: false, notices: {},
};

function translate(key, number) {
  return (strings[language][key] || strings[language].localError).replace("{number}", String(number ?? ""));
}

function element(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text !== undefined) item.textContent = text;
  return item;
}

function displayDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(language === "es" ? "es-MX" : "en-US", {
    dateStyle: "medium", timeStyle: "short",
  }).format(date);
}

function renderNotices() {
  for (const id of ["session-notice", "task-notice", "gmail-notice", "calendar-notice", "confirm-notice", "gmail-reply-notice",
    "call-notice", "call-confirm-notice",
    "reminder-status", "appointment-status"]) {
    const node = byId(id);
    const detail = state.notices[id];
    node.hidden = !detail;
    node.textContent = detail ? translate(detail.key) : "";
    node.classList.toggle("error", Boolean(detail?.error));
  }
}

function notice(id, key, error = false) {
  state.notices[id] = key ? { key, error } : null;
  renderNotices();
}

async function request(path, body, {
  speechLanguage, voiceRun, imageLanguage, imageMime, imageRun, imageQuestion, signal,
  audio = false, stream = false, keepalive = false,
} = {}) {
  if (!sessionKey) {
    notice("session-notice", "session", true);
    throw new Error("session");
  }
  const options = { headers: { "X-Assistant-Session": sessionKey }, cache: "no-store", signal, keepalive };
  if (body !== undefined) {
    options.method = "POST";
    const wav = speechLanguage || voiceRun;
    options.headers["Content-Type"] = imageMime || (wav ? "audio/wav" : "application/json");
    if (speechLanguage) options.headers["X-Assistant-Speech-Language"] = speechLanguage;
    if (voiceRun) options.headers["X-Assistant-Voice-Run"] = voiceRun;
    if (imageLanguage) options.headers["X-Assistant-Image-Language"] = imageLanguage;
    if (imageRun) options.headers["X-Assistant-Image-Run"] = imageRun;
    if (imageQuestion) options.headers["X-Assistant-Image-Question"] = encodeURIComponent(imageQuestion);
    options.body = wav || imageMime ? body : JSON.stringify(body);
  }
  let response;
  try { response = await fetch(path, options); } catch { throw new Error("network"); }
  if (response.ok && audio) {
    if (response.headers.get("Content-Type") !== "audio/wav") throw new Error("speechFailed");
    return response.arrayBuffer();
  }
  if (response.ok && stream) {
    if (!response.body || !response.headers.get("Content-Type")?.startsWith("application/x-ndjson")) {
      throw new Error(typeof stream === "string" ? stream : "chatFailed");
    }
    return response.body;
  }
  const data = await response.json().catch(() => ({ error: "localError" }));
  if (!response.ok) {
    if (data.error === "session" || data.error === "origin") notice("session-notice", data.error, true);
    throw new Error(data.error || "localError");
  }
  return data;
}

function setView(view, focusTab = false) {
  const enteringCalls = view === "calls" && state.view !== "calls";
  if (view !== "chat" && state.view === "chat") {
    stopSpeech();
    if (state.chatAudio) stopChat();
  }
  if (view !== "image" && state.view === "image") {
    cancelImageCapture();
    stopImageQuestion();
  }
  if (view !== "calls" && state.view === "calls") byId("call-player").pause();
  state.view = view;
  for (const tab of tabs) {
    const selected = tab.dataset.view === view;
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
    byId(tab.getAttribute("aria-controls")).hidden = !selected;
    if (selected && focusTab) tab.focus();
  }
  if (enteringCalls) void loadCallHistory();
}

function renderVoice() {
  const stage = voiceStages[state.voiceStage];
  const caption = byId("voice-caption");
  const status = byId("voice-status");
  const title = translate(stage.status);
  const message = state.transcript?.text ?? translate(state.voiceError || stage.caption, state.capture?.maxSeconds);
  byId("voice-console").dataset.stage = state.voiceStage;
  if (status.textContent !== title) status.textContent = title;
  if (caption.textContent !== message) caption.textContent = message;
  if (state.transcript) caption.lang = state.transcript.language;
  else caption.removeAttribute("lang");
  const partial = state.voiceStage === "listening" ? state.capture?.partialText || "" : "";
  const partialText = byId("voice-partial-text");
  byId("voice-partial").hidden = !partial;
  if (partialText.textContent !== partial) partialText.textContent = partial;
  if (partial) partialText.lang = state.capture.language;
  else partialText.removeAttribute("lang");
  byId("voice-live").disabled = voiceActive();
  byId("voice-action").disabled = Boolean(state.chatRun) || ["requesting", "transcribing"].includes(state.voiceStage);
  byId("voice-cancel").hidden = !["requesting", "listening"].includes(state.voiceStage)
    && !(state.voiceStage === "transcribing" && state.capture?.liveId);
  byId("voice-review").hidden = !state.transcript;
  byId("voice-review").disabled = Boolean(state.chatRun);
  byId("voice-action-label").textContent = translate(stage.action);
  renderChatControls();
  renderSpeechControls();
}

function voiceActive() {
  return ["requesting", "listening", "transcribing"].includes(state.voiceStage);
}

function renderSpeechControls() {
  byId("speech-language").value = state.speechLanguage || language;
  byId("speech-language").disabled = Boolean(state.speech || state.chatAudio);
  byId("speech-stop").hidden = !state.speech;
  for (const button of byId("chat-log").querySelectorAll(".speech-listen")) {
    button.disabled = Boolean(state.speech || state.chatRun || state.chatAudio) || voiceActive();
  }
  const status = byId("speech-status");
  const message = state.speechStatus ? translate(state.speechStatus.key) : "";
  if (status.textContent !== message) status.textContent = message;
  status.classList.toggle("error", Boolean(state.speechStatus?.error));
}

function stopSpeech() {
  const playback = state.speech;
  if (!playback) return;
  state.speech = null;
  state.speechStatus = null;
  playback.controller.abort();
  if (playback.source) {
    playback.source.onended = null;
    playback.source.disconnect();
  }
  void playback.context.close().catch(() => {});
  renderSpeechControls();
  renderChatControls();
}

async function listenToReply(text) {
  if (state.speech || state.chatRun || state.chatAudio || voiceActive()) return;
  let playback;
  try {
    playback = { context: new AudioContext(), controller: new AbortController() };
    state.speech = playback;
    state.speechStatus = { key: "speechLoading" };
    renderSpeechControls();
    renderChatControls();
    const [wav] = await Promise.all([
      request("/api/speech/synthesize", { text, language: state.speechLanguage || language },
        { audio: true, signal: playback.controller.signal }),
      playback.context.resume(),
    ]);
    if (state.speech !== playback) return;
    const buffer = await playback.context.decodeAudioData(wav);
    if (state.speech !== playback) return;
    playback.source = playback.context.createBufferSource();
    playback.source.buffer = buffer;
    playback.source.onended = stopSpeech;
    playback.source.connect(playback.context.destination);
    playback.source.start();
    state.speechStatus = { key: "speechPlaying" };
    renderSpeechControls();
    renderChatControls();
  } catch (error) {
    if (playback && state.speech !== playback) return;
    stopSpeech();
    const key = Object.hasOwn(strings[language], error.message) ? error.message : "speechFailed";
    state.speechStatus = { key, error: true };
    renderSpeechControls();
  }
}

function chatWebLink(prompt) {
  return /^(?:(?:resume(?: (?:este enlace|esta p[aá]gina))?|summarize(?: (?:this link|this page))?)\s+)?(https?:\/\/\S+)$/iu.exec(prompt)?.[1];
}

function chatDocumentQuery(prompt) {
  const command = /^(?:busca(?:r)? en mis documentos(?: indexados)?|search my (?:indexed )?documents for)(?:\s*:\s*|\s+|$)([\s\S]*)$/iu.exec(prompt);
  return command ? command[1].trim() : null;
}

function renderChatControls() {
  const draft = byId("chat-draft");
  const tooLong = draft.value.length > draft.maxLength;
  const status = byId("chat-status");
  const detail = tooLong ? { key: "chatInvalid", error: true } : state.chatStatus;
  const key = detail?.key || (voiceActive() && draft.value.trim() ? "chatVoiceBusy" : "");
  const message = key ? translate(key) : "";
  if (status.textContent !== message) status.textContent = message;
  status.classList.toggle("error", Boolean(detail?.error));
  const busy = Boolean(state.chatRun || state.chatToolBusy);
  draft.readOnly = busy;
  const synthesizing = state.speechStatus?.key === "speechLoading";
  byId("chat-send").disabled = busy || voiceActive() || synthesizing || tooLong || !draft.value.trim();
  byId("chat-send-listen").disabled = byId("chat-send").disabled ||
    (!state.chatImported && (Boolean(chatWebLink(draft.value.trim())) || chatDocumentQuery(draft.value.trim()) !== null));
  byId("chat-stop").hidden = !state.chatRun && !state.chatAudio;
  byId("chat-stop").disabled = Boolean(state.chatRun?.stopRequested);
  byId("chat-reset").hidden = state.chatTurns.length === 0 && byId("chat-web-result").hidden && byId("chat-document-result").hidden;
  byId("chat-reset").disabled = busy;
  byId("image-chat").disabled = busy || state.imageBusy || !byId("image-text").value.trim();
}

function renderChatPreview() {
  byId("chat-preview").hidden = !state.chatPreview;
  byId("chat-preview-label").textContent = translate(state.chatRun ? "chatAssistant" : "chatPartial");
  byId("chat-preview-text").textContent = state.chatPreview;
}

function renderChat() {
  const log = byId("chat-log");
  log.hidden = state.chatTurns.length === 0;
  const messages = state.chatTurns.flatMap((turn) => [
    ["user", "chatUser", turn.user], ["assistant", "chatAssistant", turn.assistant],
  ]);
  log.replaceChildren(...messages.map(([role, label, text]) => {
    const item = element("div", `chat-message ${role}`);
    item.append(element("strong", null, translate(label)), element("p", null, text));
    if (role === "assistant") {
      const button = element("button", "button speech-listen", translate("speechListen"));
      button.type = "button";
      button.addEventListener("click", () => void listenToReply(text));
      item.append(button);
    }
    return item;
  }));
  renderChatControls();
  renderChatPreview();
  renderSpeechControls();
}

function openChatDraft(text) {
  if (!text.trim() || state.chatRun || state.chatToolBusy) return;
  const draft = byId("chat-draft");
  setView("chat");
  if (draft.value.trim()) state.chatStatus = { key: "chatDraftExists" };
  else {
    draft.value = text;
    state.chatImported = true;
    state.chatStatus = null;
  }
  renderChatControls();
  draft.focus();
}

function renderImage() {
  const file = byId("image-file");
  const busy = state.imageBusy || Boolean(state.imageCapture || state.imageRun);
  const hasImage = Boolean(file.files.length || state.imageSnapshot);
  file.disabled = busy;
  const selector = byId("image-language");
  selector.disabled = busy;
  selector.value = state.imageLanguage || language;
  byId("image-capture").disabled = busy;
  byId("image-read").disabled = busy || !hasImage;
  byId("image-preview").hidden = !state.imageSnapshot;
  byId("image-discard").disabled = busy;
  byId("image-frame").firstElementChild?.setAttribute("aria-label", translate("imagePreview"));
  byId("image-file-preview").alt = translate("imageFilePreview");
  byId("image-result").hidden = !state.imageReady;
  const status = byId("image-status");
  const detail = state.imageStatus;
  status.textContent = detail ? translate(detail.key) : "";
  status.classList.toggle("error", Boolean(detail?.error));
  const question = byId("image-question");
  question.disabled = busy;
  byId("image-ask").disabled = busy || !hasImage || !question.value.trim();
  byId("image-stop").hidden = !state.imageRun;
  byId("image-stop").disabled = Boolean(state.imageRun?.stopRequested);
  const vision = byId("image-vision-status");
  vision.textContent = state.imageVisionStatus ? translate(state.imageVisionStatus.key) : "";
  vision.classList.toggle("error", Boolean(state.imageVisionStatus?.error));
  renderChatControls();
}

function clearImageResult() {
  byId("image-text").value = "";
  state.imageReady = false;
  state.imageStatus = null;
}

function discardImageSnapshot() {
  if (!state.imageSnapshot) return;
  state.imageSnapshot = null;
  byId("image-frame").replaceChildren();
  clearImageResult();
  clearImageAnswer();
}

function imageMime(file) {
  return file.type || (/\.png$/i.test(file.name) ? "image/png" : /\.jpe?g$/i.test(file.name) ? "image/jpeg" : "");
}

function setFilePreview(file) {
  const preview = byId("image-file-preview");
  if (state.imageFileUrl) URL.revokeObjectURL(state.imageFileUrl);
  state.imageFileUrl = file?.size > 0 && file.size <= maxImageBytes && ["image/png", "image/jpeg"].includes(imageMime(file))
    ? URL.createObjectURL(file) : null;
  preview.hidden = !state.imageFileUrl;
  if (state.imageFileUrl) preview.src = state.imageFileUrl;
  else preview.removeAttribute("src");
}

function clearImageAnswer() {
  byId("image-answer").hidden = true;
  byId("image-answer-text").textContent = "";
  state.imageVisionStatus = null;
}

function cancelImageCapture() {
  if (!state.imageCapture) return;
  state.imageCapture.abort();
  state.imageStatus = null;
}

async function drawCaptureFrame(track, signal) {
  const listeners = new AbortController();
  const fail = () => new Error("imageCaptureFailed");
  let timer;
  let bitmap;
  try {
    bitmap = await new Promise((resolve, reject) => {
      const options = { once: true, signal: listeners.signal };
      track.addEventListener("ended", () => reject(fail()), options);
      signal.addEventListener("abort", () => reject(signal.reason), options);
      timer = setTimeout(() => reject(fail()), 5000);
      new ImageCapture(track).grabFrame().then((frame) => {
        if (listeners.signal.aborted) frame.close();
        else resolve(frame);
      }, reject);
    });
    signal.throwIfAborted();
    const { width, height } = bitmap;
    if (!width || !height) throw fail();
    const scale = Math.min(1, maxImageSide / width, maxImageSide / height, Math.sqrt(maxImagePixels / (width * height)));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.floor(width * scale));
    canvas.height = Math.max(1, Math.floor(height * scale));
    canvas.setAttribute("role", "img");
    canvas.getContext("2d", { alpha: false }).drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    return canvas;
  } finally {
    clearTimeout(timer);
    listeners.abort();
    bitmap?.close();
  }
}

async function captureImage() {
  if (state.imageBusy || state.imageCapture || state.imageRun) return;
  if (!navigator.mediaDevices?.getDisplayMedia || typeof globalThis.ImageCapture !== "function") {
    state.imageStatus = { key: "imageCaptureUnavailable", error: true };
    renderImage();
    return;
  }
  const capture = new AbortController();
  state.imageCapture = capture;
  state.imageStatus = { key: "imageCaptureChoosing" };
  renderImage();
  try {
    const options = {
      video: { width: { ideal: 1920 }, height: { ideal: 1080 } },
      audio: false, monitorTypeSurfaces: "exclude",
      selfBrowserSurface: "exclude", surfaceSwitching: "exclude",
    };
    if (typeof globalThis.CaptureController?.prototype?.setFocusBehavior === "function") {
      const controller = new CaptureController();
      controller.setFocusBehavior("no-focus-change");
      options.controller = controller;
    }
    const stream = await navigator.mediaDevices.getDisplayMedia(options);
    let canvas;
    try {
      capture.signal.throwIfAborted();
      const [track] = stream.getVideoTracks();
      if (!["browser", "window"].includes(track?.getSettings().displaySurface)) throw new Error("imageCaptureSurface");
      canvas = await drawCaptureFrame(track, capture.signal);
    } finally {
      stream.getTracks().forEach((item) => item.stop());
    }
    let blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
    if (blob?.size > maxImageBytes) blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.92));
    capture.signal.throwIfAborted();
    if (!blob?.size) throw new Error("imageCaptureFailed");
    if (blob.size > maxImageBytes) throw new Error("imageTooLarge");
    byId("image-file").value = "";
    setFilePreview(null);
    byId("image-frame").replaceChildren(canvas);
    state.imageSnapshot = blob;
    clearImageResult();
    clearImageAnswer();
    state.imageStatus = { key: "imageCaptureReady" };
  } catch (error) {
    if (!capture.signal.aborted) {
      const denied = ["NotAllowedError", "PermissionDeniedError"].includes(error.name);
      const key = ["imageCaptureSurface", "imageTooLarge"].includes(error.message) ? error.message : "imageCaptureFailed";
      state.imageStatus = { key: denied ? "imageCaptureCancelled" : key, error: !denied };
    }
  } finally {
    state.imageCapture = null;
    renderImage();
  }
}

async function readImage(event) {
  event.preventDefault();
  const file = state.imageSnapshot || byId("image-file").files[0];
  if (!file || state.imageBusy || state.imageCapture || state.imageRun) return;
  const type = imageMime(file);
  const field = byId("image-text");
  clearImageResult();
  if (file.size > maxImageBytes || !file.size || !["image/png", "image/jpeg"].includes(type)) {
    state.imageStatus = { key: file.size > maxImageBytes ? "imageTooLarge" : "imageInvalid", error: true };
    renderImage();
    return;
  }
  const imageLanguage = state.imageLanguage || language;
  state.imageBusy = true;
  state.imageStatus = { key: "imageLoading" };
  renderImage();
  try {
    const response = await request("/api/image/ocr", file, { imageMime: type, imageLanguage });
    field.value = response.text;
    field.lang = imageLanguage === "es" ? "es-MX" : "en-US";
    state.imageReady = true;
    state.imageStatus = { key: "imageFound" };
  } catch (error) {
    const key = Object.hasOwn(strings[language], error.message) ? error.message : "imageFailed";
    state.imageStatus = { key, error: true };
  } finally {
    state.imageBusy = false;
    renderImage();
  }
}

async function cancelImageQuestion(run) {
  if (!run.started || run.cancelSent) return;
  run.cancelSent = true;
  try {
    await request("/api/image/cancel", { id: run.id }, { keepalive: true });
  } catch {
    run.controller.abort();
  }
}

function stopImageQuestion() {
  const run = state.imageRun;
  if (!run || run.stopRequested) return;
  run.stopRequested = true;
  state.imageVisionStatus = { key: "imageVisionStopping" };
  renderImage();
  void cancelImageQuestion(run);
}

async function askImage(event) {
  event.preventDefault();
  if (byId("image-ask").disabled) return;
  const file = state.imageSnapshot || byId("image-file").files[0];
  const mime = imageMime(file);
  const question = byId("image-question").value.trim();
  clearImageAnswer();
  if (!file.size || file.size > maxImageBytes || !["image/png", "image/jpeg"].includes(mime)) {
    state.imageVisionStatus = { key: file.size > maxImageBytes ? "imageTooLarge" : "imageInvalid", error: true };
    renderImage();
    return;
  }
  const run = { id: crypto.randomUUID().replaceAll("-", ""), controller: new AbortController(), language };
  state.imageRun = run;
  state.imageVisionStatus = { key: "imageVisionLoading" };
  renderImage();
  try {
    const stream = await request("/api/image/ask", file, {
      imageMime: mime, imageLanguage: run.language, imageRun: run.id, imageQuestion: question,
      stream: "imageVisionFailed", signal: run.controller.signal,
    });
    for await (const result of readEvents(stream, "imageVisionFailed")) {
      if (!run.started && result.type === "started") {
        run.started = true;
        if (run.stopRequested) void cancelImageQuestion(run);
      } else if (run.started && (result.type === "cancelled" || result.type === "done")) {
        if (run.stopRequested || result.type === "cancelled") {
          state.imageVisionStatus = { key: "imageVisionCancelled" };
        } else {
          if (typeof result.text !== "string" || !result.text.trim()) throw new Error("imageVisionFailed");
          const answer = byId("image-answer-text");
          answer.textContent = result.text;
          answer.lang = run.language;
          byId("image-answer").hidden = false;
          state.imageVisionStatus = null;
        }
        return;
      } else {
        throw new Error(result.type === "error" ? result.error : "imageVisionFailed");
      }
    }
  } catch (error) {
    const key = Object.hasOwn(strings[language], error.message) ? error.message : "imageVisionFailed";
    state.imageVisionStatus = run.stopRequested ? { key: "imageVisionCancelled" } : { key, error: true };
  } finally {
    state.imageRun = null;
    renderImage();
  }
}

async function cancelChat(run) {
  if (!run.started || run.cancelSent) return;
  run.cancelSent = true;
  try {
    await request("/api/chat/cancel", { id: run.id }, { keepalive: true });
  } catch {
    run.controller.abort();
  }
}

function stopChatAudio() {
  const playback = state.chatAudio;
  if (!playback) return;
  state.chatAudio = null;
  for (const source of playback.sources) {
    source.onended = null;
    source.disconnect();
  }
  playback.sources.clear();
  void playback.context.close().catch(() => {});
  state.speechStatus = null;
  renderSpeechControls();
  renderChatControls();
}

function showChatAudioError(key) {
  stopChatAudio();
  state.speechStatus = { key, error: true };
  renderSpeechControls();
}

function beginChatAudio() {
  stopSpeech();
  state.speechStatus = null;
  try {
    const context = new AudioContext();
    const playback = {
      context, ready: context.resume().then(() => true, () => false),
      nextStart: 0, sources: new Set(), finished: false,
    };
    state.chatAudio = playback;
    return playback;
  } catch {
    showChatAudioError("speechFailed");
    return null;
  }
}

async function scheduleChatAudio(playback, encoded) {
  if (!playback || state.chatAudio !== playback) return;
  try {
    const ready = await playback.ready;
    if (state.chatAudio !== playback) return;
    if (!ready) throw new Error("speechFailed");
    const bytes = Uint8Array.from(atob(encoded), (character) => character.charCodeAt(0));
    const audio = await playback.context.decodeAudioData(bytes.buffer);
    if (state.chatAudio !== playback) return;
    const source = playback.context.createBufferSource();
    source.buffer = audio;
    source.connect(playback.context.destination);
    playback.sources.add(source);
    source.onended = () => {
      playback.sources.delete(source);
      if (playback.finished && !playback.sources.size) stopChatAudio();
    };
    const start = Math.max(playback.context.currentTime, playback.nextStart);
    source.start(start);
    playback.nextStart = start + audio.duration;
    state.speechStatus = { key: "speechPlaying" };
    renderSpeechControls();
  } catch {
    if (state.chatAudio === playback) showChatAudioError("speechFailed");
  }
}

function stopChat() {
  stopChatAudio();
  const run = state.chatRun;
  if (!run || run.stopRequested) return;
  run.stopRequested = true;
  state.chatStatus = { key: "chatStopping" };
  renderChatControls();
  void cancelChat(run);
}

async function* readEvents(body, failure) {
  const reader = body.pipeThrough(new TextDecoderStream("utf-8", { fatal: true })).getReader();
  let pending = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) throw new Error(failure);
      const lines = (pending + value).split("\n");
      pending = lines.pop();
      for (const line of lines) yield JSON.parse(line);
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

async function readChatReply(body, run) {
  for await (const event of readEvents(body, "chatFailed")) {
    if (!run.started) {
      if (event.type !== "started") throw new Error("chatFailed");
      run.started = true;
      if (run.stopRequested) void cancelChat(run);
    } else if (event.type === "delta" && typeof event.text === "string") {
      if (!run.stopRequested) {
        state.chatPreview += event.text;
        renderChatPreview();
      }
    } else if (event.type === "audio" && typeof event.wav === "string") {
      if (!run.stopRequested) await scheduleChatAudio(run.audio, event.wav);
    } else if (event.type === "text_done") {
      run.textFinished = true;
      if (!run.stopRequested && state.chatAudio === run.audio) {
        state.chatStatus = { key: "chatAudioFinishing" };
        renderChatControls();
      }
    } else if (event.type === "speech_error") {
      if (!run.stopRequested && state.chatAudio === run.audio) {
        const key = Object.hasOwn(strings[language], event.error) ? event.error : "speechFailed";
        showChatAudioError(key);
      }
    } else if (event.type === "done" && typeof event.text === "string" && event.text.trim()) {
      return event.text;
    } else if (event.type === "cancelled") {
      return null;
    } else {
      throw new Error(event.type === "error" ? event.error || "chatFailed" : "chatFailed");
    }
  }
}

function renderReminder() {
  const reminder = state.reminder;
  if (!reminder) return;
  const { review, busy } = reminder;
  const formatter = new Intl.DateTimeFormat(language === "es" ? "es-MX" : "en-US", {
    year: "numeric", month: "short", day: "numeric",
    hour: "numeric", minute: "2-digit", second: "2-digit", timeZoneName: "shortOffset",
  });
  const zone = formatter.resolvedOptions().timeZone;
  byId("reminder-fields").hidden = Boolean(review);
  byId("reminder-text").disabled = busy;
  byId("reminder-when").disabled = busy;
  byId("reminder-zone").textContent = zone;
  byId("reminder-reviewed").hidden = !review;
  byId("reminder-review").hidden = Boolean(review);
  byId("reminder-edit").hidden = !review;
  byId("reminder-save").hidden = !review;
  for (const id of ["reminder-review", "reminder-save", "reminder-edit", "reminder-cancel"]) byId(id).disabled = busy;
  if (review) {
    byId("reminder-preview-text").textContent = review.text;
    const time = byId("reminder-preview-time");
    time.dateTime = review.due;
    time.textContent = `${formatter.format(new Date(review.due))} · ${zone}`;
  }
}

async function reviewReminder() {
  const reminder = state.reminder;
  if (!reminder || reminder.busy || reminder.review) return;
  const text = byId("reminder-text").value.trim();
  if (!text || text.length > 240) {
    notice("reminder-status", "reminderText", true);
    byId("reminder-text").focus();
    return;
  }
  const due = resolveReminderTime(byId("reminder-when").value);
  if (!due || due <= new Date()) {
    notice("reminder-status", due ? "reminderPast" : "reminderDate", true);
    byId("reminder-when").focus();
    return;
  }
  reminder.busy = true;
  notice("reminder-status", null);
  renderReminder();
  try {
    reminder.review = await request("/api/chat/reminders/preview", { text, due: due.toISOString() });
  } catch (error) {
    notice("reminder-status", error.message, true);
  } finally {
    reminder.busy = false;
    renderReminder();
    byId(reminder.review ? "reminder-save" : "reminder-review").focus();
  }
}

function closeReminder() {
  state.reminder = null;
  notice("reminder-status", null);
  reminderDialog.close();
  byId("chat-draft").focus();
}

function showReminderSaved(reminder, created) {
  const draft = byId("chat-draft");
  if (draft.value.trim() === reminder.prompt) draft.value = "";
  state.chatStatus = { key: created ? "reminderSaved" : "reminderAlreadySaved" };
  closeReminder();
  renderChatControls();
}

async function finishReminder(action) {
  const reminder = state.reminder;
  if (!reminder || reminder.busy) return;
  if (!reminder.review) {
    if (action === "cancel") closeReminder();
    return;
  }
  const { review } = reminder.review;
  reminder.busy = true;
  notice("reminder-status", null);
  renderReminder();
  try {
    if (action === "confirm") {
      const result = await request("/api/chat/reminders/confirm", { review, confirmed: true });
      showReminderSaved(reminder, result.created);
    } else {
      await request("/api/chat/reminders/cancel", { review });
      if (action === "cancel") closeReminder();
      else reminder.review = null;
    }
  } catch (error) {
    if (error.message === "reminderAlreadySaved") showReminderSaved(reminder, false);
    else {
      if (["reminderPast", "reminderReviewExpired"].includes(error.message)) reminder.review = null;
      notice("reminder-status", error.message, true);
    }
  } finally {
    reminder.busy = false;
    if (state.reminder) {
      renderReminder();
      byId(reminder.review ? "reminder-save" : "reminder-text").focus();
    }
  }
}

function renderAppointment() {
  const review = state.appointment?.review;
  const locale = language === "es" ? "es-MX" : "en-US";
  const zone = review?.zone || Intl.DateTimeFormat().resolvedOptions().timeZone;
  const formatter = new Intl.DateTimeFormat(locale, {
    year: "numeric", month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
    timeZone: zone, timeZoneName: "shortOffset",
  });
  byId("appointment-zone").textContent = zone;
  byId("appointment-fields").hidden = Boolean(review);
  byId("appointment-reviewed").hidden = !review;
  byId("appointment-review").hidden = Boolean(review);
  byId("appointment-edit").hidden = !review;
  byId("appointment-download").hidden = !review;
  byId("appointment-preview-title").textContent = review?.title || "";
  byId("appointment-preview-zone").textContent = review?.zone || "";
  byId("appointment-length").textContent = review
    ? new Intl.NumberFormat(locale, { style: "unit", unit: "minute", unitDisplay: "long" }).format(review.duration) : "";
  for (const key of ["start", "end"]) {
    const time = byId(`appointment-${key}`);
    time.textContent = review ? formatter.format(review[key]) : "";
    if (review) time.dateTime = review[key].toISOString();
    else time.removeAttribute("datetime");
  }
}

function reviewAppointment() {
  if (!state.appointment || state.appointment.review) return;
  const fields = Object.fromEntries(["title", "date", "time", "duration"].map((key) => [key, byId(`appointment-${key}`).value]));
  const result = reviewAppointmentDraft(fields);
  notice("appointment-status", result.issue, Boolean(result.issue));
  if (result.issue) {
    byId(result.field).focus();
    return;
  }
  state.appointment.review = result;
  state.appointment.calendarIdentity = null;
  renderAppointment();
  byId("appointment-edit").focus();
}

function openAppointment(draft) {
  if (appointmentDialog.open) return;
  stopSpeech();
  stopChatAudio();
  state.appointment = { review: null };
  for (const key of ["title", "date", "time", "duration"]) byId(`appointment-${key}`).value = draft[key];
  notice("appointment-status", draft.issue, Boolean(draft.issue));
  renderAppointment();
  appointmentDialog.showModal();
  if (draft.issue) {
    const field = draft.issue === "appointmentAlternatives" ? "title"
      : draft.issue === "appointmentDate" ? "date" : "time";
    byId(`appointment-${field}`).focus();
  } else reviewAppointment();
}

function downloadFile(file, name) {
  const url = URL.createObjectURL(file);
  const link = element("a");
  link.href = url;
  link.download = name;
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  link.click();
}

function downloadAppointment() {
  const appointment = state.appointment;
  if (!appointmentDialog.open || !appointment?.review) return;
  try {
    appointment.calendarIdentity ??= { id: crypto.randomUUID(), stamp: new Date() };
    const contents = serializeAppointmentCalendar(appointment.review, appointment.calendarIdentity);
    const file = new Blob([contents], { type: "text/calendar;charset=utf-8" });
    downloadFile(file, "kira-appointment.ics");
    notice("appointment-status", null);
  } catch {
    notice("appointment-status", "appointmentDownloadFailed", true);
  }
}

function showWebSummary(result = null) {
  byId("chat-web-result").hidden = !result;
  byId("chat-web-title").textContent = result?.title || "";
  byId("chat-web-summary").replaceChildren(...(result?.summary ?? []).map((text) => element("li", null, text)));
  const source = byId("chat-web-source");
  if (result) source.href = result.url;
  else source.removeAttribute("href");
}

function showDocumentMatches(matches = []) {
  byId("chat-document-result").hidden = matches.length === 0;
  byId("chat-document-matches").replaceChildren(...matches.map(({ source, first_line, last_line, text }) => {
    const item = element("li");
    const lines = first_line === last_line ? `L${first_line}` : `L${first_line}–${last_line}`;
    const citation = element("strong", null, `${source} · ${lines}`);
    const excerpt = element("p", null, text);
    excerpt.dir = "auto";
    item.append(citation, excerpt);
    return item;
  }));
}

async function runChatTool(draft, loading, fallback, action) {
  stopChatAudio();
  state.chatToolBusy = true;
  state.chatPreview = "";
  state.chatStatus = { key: loading };
  showWebSummary();
  showDocumentMatches();
  renderChatPreview();
  renderChatControls();
  try {
    const key = await action();
    draft.value = "";
    state.chatStatus = { key };
  } catch (error) {
    const key = Object.hasOwn(strings[language], error.message) ? error.message : fallback;
    state.chatStatus = { key, error: true };
  } finally {
    state.chatToolBusy = false;
    renderChatControls();
  }
}

async function sendChat(event) {
  event.preventDefault();
  if (byId("chat-send").disabled) return;
  const draft = byId("chat-draft");
  const prompt = draft.value.trim();
  const url = state.chatImported ? null : chatWebLink(prompt);
  if (url) {
    await runChatTool(draft, "webLoading", "webUnavailable", async () => {
      showWebSummary(await request("/api/chat/web", { url }));
      return "webReady";
    });
    return;
  }
  const query = state.chatImported ? null : chatDocumentQuery(prompt);
  if (query !== null) {
    await runChatTool(draft, "documentsLoading", "documentsUnavailable", async () => {
      const { matches } = await request("/api/chat/documents", { query });
      showDocumentMatches(matches);
      return matches.length ? "documentsReady" : "documentsEmpty";
    });
    return;
  }
  const period = state.chatImported ? null : calendarPeriod(prompt);
  if (period) {
    setView("calendar", true);
    if (!state.calendar.busy) {
      draft.value = "";
      renderChatControls();
      await selectCalendarPeriod(period);
    }
    return;
  }
  const appointment = state.chatImported ? null : parseAppointmentDraft(prompt);
  if (appointment) {
    openAppointment(appointment);
    return;
  }
  const reminder = state.chatImported ? null : parseReminderDraft(prompt);
  if (reminder) {
    if (state.reminder) return;
    stopSpeech();
    stopChatAudio();
    state.reminder = { prompt, review: null, busy: false };
    byId("reminder-text").value = reminder.text;
    byId("reminder-when").value = reminder.when;
    notice("reminder-status", reminder.issue, Boolean(reminder.issue));
    renderReminder();
    reminderDialog.showModal();
    if (reminder.issue) byId("reminder-when").focus();
    else await reviewReminder();
    return;
  }
  const turns = state.chatTurns.slice(-3).map(({ user, assistant }) => ({
    user, assistant: Array.from(assistant).slice(0, 4096).join(""),
  }));
  stopChatAudio();
  const audio = event.submitter === byId("chat-send-listen") ? beginChatAudio() : null;
  const speechLanguage = audio ? state.speechLanguage || language : undefined;
  const run = { id: crypto.randomUUID().replaceAll("-", ""), controller: new AbortController(), audio };
  state.chatRun = run;
  state.chatPreview = "";
  state.chatStatus = { key: "chatGenerating" };
  renderChatPreview();
  renderVoice();
  try {
    const stream = await request("/api/chat/stream", { prompt, turns, id: run.id, speech_language: speechLanguage },
      { stream: true, signal: run.controller.signal });
    const reply = await readChatReply(stream, run);
    if (reply === null) {
      stopChatAudio();
      state.chatStatus = { key: "chatCancelled" };
    } else {
      state.chatTurns.push({ user: prompt, assistant: reply });
      state.chatPreview = "";
      draft.value = "";
      state.chatImported = false;
      state.chatStatus = null;
      if (audio && state.chatAudio === audio) {
        audio.finished = true;
        if (!audio.sources.size) stopChatAudio();
      }
    }
  } catch (error) {
    stopChatAudio();
    const key = Object.hasOwn(strings[language], error.message) ? error.message : "chatFailed";
    state.chatStatus = { key, error: true };
  } finally {
    state.chatRun = null;
    renderVoice();
    renderChat();
  }
}

function releaseCapture(capture) {
  clearTimeout(capture.timer);
  if (capture.node) capture.node.port.onmessage = null;
  capture.stream?.getTracks().forEach((track) => track.stop());
  if (capture.context) void capture.context.close().catch(() => {});
}

function cancelLiveVoice(capture) {
  if (!capture.liveId) return;
  const id = capture.liveId;
  capture.liveId = null;
  void request("/api/voice/live/cancel", { id }, { keepalive: true }).catch(() => {});
}

function cancelCapture() {
  const capture = state.capture;
  if (!capture) return;
  state.capture = null;
  releaseCapture(capture);
  capture.partial?.abort();
  capture.final?.abort();
  cancelLiveVoice(capture);
  state.voiceStage = "idle";
  renderVoice();
}

async function encodeVoiceWav({ chunks, length: frames, sampleRate: inputRate }) {
  const sampleRate = 16000;
  const length = Math.floor(frames * sampleRate / inputRate);
  if (length < Math.floor(sampleRate / 3)) throw new Error("voiceTooShort");
  const resampler = new OfflineAudioContext(1, length, sampleRate);
  const input = resampler.createBuffer(1, frames, inputRate);
  const channel = input.getChannelData(0);
  let offset = 0;
  for (const chunk of chunks) {
    channel.set(chunk, offset);
    offset += chunk.length;
  }
  const source = resampler.createBufferSource();
  source.buffer = input;
  source.connect(resampler.destination);
  source.start();
  const result = await resampler.startRendering();
  const wav = new DataView(new ArrayBuffer(44 + length * 2));
  // RIFF/WAVE header for mono, signed 16-bit PCM.
  wav.setUint32(0, 0x52494646);
  wav.setUint32(4, wav.byteLength - 8, true);
  wav.setUint32(8, 0x57415645);
  wav.setUint32(12, 0x666d7420);
  wav.setUint32(16, 16, true);
  wav.setUint16(20, 1, true);
  wav.setUint16(22, 1, true);
  wav.setUint32(24, sampleRate, true);
  wav.setUint32(28, sampleRate * 2, true);
  wav.setUint16(32, 2, true);
  wav.setUint16(34, 16, true);
  wav.setUint32(36, 0x64617461);
  wav.setUint32(40, length * 2, true);
  result.getChannelData(0).forEach((sample, index) => {
    const clipped = Math.max(-1, Math.min(1, sample));
    wav.setInt16(44 + index * 2, clipped * (clipped < 0 ? 32768 : 32767), true);
  });
  return wav.buffer;
}

async function requestVoicePartial(capture) {
  const partial = new AbortController();
  capture.partial = partial;
  capture.nextPartialAt = capture.length + Math.ceil(capture.sampleRate * voicePartialSeconds);
  try {
    const wav = await encodeVoiceWav({
      chunks: capture.chunks.slice(), length: capture.length, sampleRate: capture.sampleRate,
    });
    if (partial.signal.aborted) return;
    const data = await request("/api/voice/live/partial", wav, { voiceRun: capture.liveId, signal: partial.signal });
    if (state.capture !== capture || state.voiceStage !== "listening" || partial.signal.aborted) return;
    capture.partialText = data.text;
    renderVoice();
  } catch {
    // A quiet or busy interval can leave the last partial visible until the next snapshot.
  } finally {
    capture.partial = null;
  }
}

function reportVoiceError(code) {
  state.voiceError = Object.hasOwn(strings[language], code) ? code : "voiceFailed";
  state.voiceStage = "error";
  renderVoice();
}

async function finishCapture(capture) {
  if (state.capture !== capture || state.voiceStage !== "listening") return;
  releaseCapture(capture);
  capture.partial?.abort();
  capture.final = new AbortController();
  state.voiceStage = "transcribing";
  renderVoice();
  try {
    const wav = await encodeVoiceWav(capture);
    if (state.capture !== capture) return;
    const signal = capture.final.signal;
    const data = capture.liveId
      ? await request("/api/voice/live/finish", wav, { voiceRun: capture.liveId, signal })
      : await request("/api/voice/transcribe", wav, { speechLanguage: capture.language, signal });
    if (state.capture !== capture) return;
    state.capture = null;
    state.transcript = { text: data.text, language: capture.language };
    state.voiceStage = "response";
    renderVoice();
  } catch (error) {
    if (state.capture === capture) {
      cancelLiveVoice(capture);
      state.capture = null;
      reportVoiceError(error.message);
    }
  }
}

async function startCapture() {
  stopSpeech();
  stopChatAudio();
  const capture = { language, live: byId("voice-live").checked, chunks: [], length: 0 };
  state.capture = capture;
  state.voiceError = null;
  state.transcript = null;
  state.voiceStage = "requesting";
  renderVoice();
  try {
    if (!navigator.mediaDevices?.getUserMedia || !window.AudioContext || !window.AudioWorkletNode) {
      throw new Error("voiceBrowser");
    }
    const status = await request("/api/voice");
    if (state.capture !== capture) return;
    if (!status.ready) throw new Error("voiceUnavailable");
    capture.maxSeconds = status.max_seconds;
    capture.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } });
    if (state.capture !== capture) {
      releaseCapture(capture);
      return;
    }
    capture.context = new AudioContext();
    await capture.context.audioWorklet.addModule("/voice-capture.js");
    await capture.context.resume();
    if (state.capture !== capture) return;
    capture.sampleRate = capture.context.sampleRate;
    const limit = capture.maxSeconds * capture.sampleRate;
    if (capture.live) {
      const data = await request("/api/voice/live/start", { language: capture.language });
      capture.liveId = data.id;
      if (state.capture !== capture) {
        cancelLiveVoice(capture);
        return;
      }
      capture.nextPartialAt = Math.ceil(capture.sampleRate * voicePartialSeconds);
    }
    capture.node = new AudioWorkletNode(capture.context, "voice-capture");
    capture.node.port.onmessage = ({ data }) => {
      if (state.capture !== capture) return;
      const chunk = data.subarray(0, limit - capture.length);
      capture.chunks.push(chunk);
      capture.length += chunk.length;
      if (capture.length >= limit) void finishCapture(capture);
      else if (capture.liveId && !capture.partial && capture.length >= capture.nextPartialAt) {
        void requestVoicePartial(capture);
      }
    };
    capture.context.createMediaStreamSource(capture.stream).connect(capture.node);
    capture.node.connect(capture.context.destination);
    state.voiceStage = "listening";
    capture.timer = setTimeout(() => finishCapture(capture), capture.maxSeconds * 1000);
    renderVoice();
  } catch (error) {
    if (state.capture !== capture) return;
    releaseCapture(capture);
    cancelLiveVoice(capture);
    state.capture = null;
    const errors = { NotAllowedError: "voiceDenied", NotFoundError: "voiceDevice", NotReadableError: "voiceDevice" };
    reportVoiceError(errors[error.name] || error.message);
  }
}

function taskRow(task, actions) {
  const row = element("div", "task-row");
  const copy = element("div", "row-copy");
  copy.append(element("span", "row-title", task.title),
    element("span", "row-date", task.due ? displayDate(task.due) : translate("noDate")));
  if (!actions) {
    const marker = element("span", `task-marker ${task.status}`);
    const icon = element("span", "icon icon-clock");
    marker.setAttribute("aria-hidden", "true");
    marker.append(icon);
    row.append(marker);
  }
  row.append(copy, element("span", `badge ${task.status}`, translate(`${task.status}Badge`)));
  if (actions && task.status !== "completed") {
    const complete = element("button", "button quiet", translate("complete"));
    complete.type = "button";
    complete.disabled = state.taskBusy;
    complete.addEventListener("click", () => completeTask(task.id));
    row.append(complete);
  }
  return row;
}

function renderTasks() {
  const home = byId("home-tasks");
  const list = byId("tasks-list");
  const counts = { open: 0, overdue: 0, completed: 0 };
  for (const task of state.tasks) counts[task.status] += 1;
  for (const status of Object.keys(counts)) {
    byId(`count-${status}`).textContent = state.loadingTasks || state.taskError ? "—" : counts[status];
  }
  byId("add-task").disabled = state.taskBusy;
  byId("refresh-tasks").disabled = state.loadingTasks || state.taskBusy;
  if (state.loadingTasks || state.taskError) {
    const key = state.loadingTasks ? "loading" : state.taskError;
    home.replaceChildren(element("p", "empty", translate(key)));
    list.replaceChildren(element("p", "empty", translate(key)));
    return;
  }
  const active = state.tasks.filter((task) => task.status !== "completed");
  home.replaceChildren(...(active.length ? active.slice(0, 2).map((task) => taskRow(task, false))
    : [element("p", "empty", translate("noActive"))]));
  const filter = byId("task-filter").value;
  const visible = filter === "all" ? state.tasks : filter === "active" ? active
    : state.tasks.filter((task) => task.status === filter);
  list.replaceChildren(...(visible.length ? visible.map((task) => taskRow(task, true))
    : [element("p", "empty", translate("noFilter"))]));
}

const engineLabels = {
  chat: "diagnosticsChat", transcription: "diagnosticsTranscription", synthesis: "diagnosticsSynthesis", ocr: "diagnosticsOcr",
};
const engineStatuses = {
  available: "diagnosticsAvailable", unavailable: "diagnosticsUnavailable", passed: "diagnosticsPassed",
  failed: "diagnosticsFailed", timeout: "diagnosticsTimeout",
};

function renderDiagnostics() {
  const { engines, busy, status, error } = state.diagnostics;
  const check = byId("diagnostics-check");
  const run = byId("diagnostics-run");
  check.disabled = busy;
  run.hidden = !engines;
  run.disabled = busy || !engines?.some((item) => item.status !== "unavailable");
  const notice = byId("diagnostics-status");
  notice.hidden = !status;
  notice.textContent = status ? translate(status) : "";
  notice.classList.toggle("error", error);
  const results = byId("diagnostics-results");
  results.hidden = !engines;
  const format = new Intl.NumberFormat(language === "es" ? "es-MX" : "en-US", { maximumFractionDigits: 2 });
  results.replaceChildren(...(engines || []).map(({ engine, status: outcome, elapsed_ms: elapsed }) => {
    const row = element("div");
    const time = elapsed === null ? "" : ` · ${format.format(elapsed / 1000)} s`;
    const value = element("dd", "", translate(engineStatuses[outcome]) + time);
    value.dataset.status = outcome;
    row.append(element("dt", "", translate(engineLabels[engine])), value);
    return row;
  }));
}

async function checkDiagnostics(run = false) {
  const diagnostic = state.diagnostics;
  if (diagnostic.busy) return;
  diagnostic.busy = true;
  diagnostic.error = false;
  diagnostic.status = run ? "diagnosticsTesting" : "diagnosticsChecking";
  renderDiagnostics();
  try {
    const data = await request("/api/diagnostics", run ? { run: true } : undefined);
    diagnostic.engines = data.engines;
    const available = data.engines.some((item) => item.status === "available");
    diagnostic.status = run ? "diagnosticsDone" : available ? "diagnosticsReady" : "diagnosticsEmpty";
  } catch (error) {
    diagnostic.error = true;
    diagnostic.status = Object.hasOwn(strings[language], error.message) ? error.message : "localError";
  } finally {
    diagnostic.busy = false;
    renderDiagnostics();
  }
}

async function loadTasks() {
  state.loadingTasks = true;
  renderTasks();
  try {
    state.tasks = (await request("/api/tasks")).tasks;
    state.taskError = null;
  } catch (error) {
    state.taskError = error.message;
  } finally {
    state.loadingTasks = false;
    renderTasks();
  }
}

async function completeTask(id) {
  if (state.taskBusy) return;
  state.taskBusy = true;
  renderTasks();
  try {
    await request("/api/tasks/complete", { id });
    notice("task-notice", "taskCompleted");
    await loadTasks();
  } catch (error) {
    notice("task-notice", error.message, true);
  } finally {
    state.taskBusy = false;
    renderTasks();
  }
}

byId("task-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (state.taskBusy) return;
  state.taskBusy = true;
  renderTasks();
  try {
    const dateText = byId("task-due").value;
    const due = dateText ? new Date(dateText).toISOString() : null;
    await request("/api/tasks/add", { title: byId("task-title").value, due });
    event.target.reset();
    byId("task-filter").value = "active";
    notice("task-notice", "taskAdded");
    await loadTasks();
  } catch (error) {
    notice("task-notice", error instanceof RangeError ? "taskDate" : error.message, true);
  } finally {
    state.taskBusy = false;
    renderTasks();
  }
});

function deadlineLabel(suggestion) {
  if (suggestion.due) return displayDate(suggestion.due);
  return suggestion.deadline ? `${translate("pendingDate")} · ${suggestion.deadline}` : translate("noDate");
}

function renderReview() {
  const card = byId("gmail-review");
  const review = state.review;
  if (!review) {
    card.replaceChildren(element("p", "empty", translate(state.selected && state.gmailBusy ? "loading" : "gmailPick")));
    return;
  }
  card.replaceChildren(element("h3", "", review.subject || translate("noSubject")));
  const reply = element("button", "button", translate("gmailReplyOpen"));
  reply.id = "open-gmail-reply";
  reply.type = "button";
  reply.addEventListener("click", openGmailReply);
  card.append(reply);
  if (review.html) card.append(element("p", "muted", translate("html")));
  if (review.body_issue) {
    card.append(element("p", "empty", translate("noBody")));
    return;
  }
  card.append(element("h4", "", translate("summary")));
  if (!review.summary.length) card.append(element("p", "empty", translate("noSummary")));
  for (const excerpt of review.summary) {
    const sameLine = excerpt.first_line === excerpt.last_line;
    const lines = sameLine ? excerpt.first_line : `${excerpt.first_line}–${excerpt.last_line}`;
    const block = element("blockquote", "excerpt", excerpt.text);
    block.append(element("span", "muted", translate(sameLine ? "line" : "lines", lines)));
    card.append(block);
  }
  if (review.review_lines.length) {
    card.append(element("p", "notice", translate("reviewDates", review.review_lines.join(", "))));
  }
  card.append(element("h4", "", translate("suggestions")));
  if (review.suggestion_limit) card.append(element("p", "muted", translate("moreSuggestions", review.suggestion_limit)));
  if (!review.suggestions.length) card.append(element("p", "empty", translate("noSuggestions")));
  review.suggestions.forEach((item, index) => {
    const suggestion = element("div", "suggestion");
    suggestion.append(element("strong", "row-title", item.title));
    if (item.owner) suggestion.append(element("p", "muted", `${translate("owner")} · ${item.owner}`));
    suggestion.append(element("p", "muted", deadlineLabel(item)),
      element("blockquote", "excerpt", `${translate("line", item.line)} · ${item.evidence}`));
    const save = element("button", "button", translate("save"));
    save.type = "button";
    save.addEventListener("click", () => openConfirmation("gmail", review.review, index, item));
    suggestion.append(save);
    card.append(suggestion);
  });
}

function renderCallControls() {
  const { busy, review, result } = state.calls;
  byId("call-start").textContent = translate(byId("call-direction").value === "outbound" ? "callReviewTitle" : "callStart");
  for (const id of ["call-start", "call-direction", "call-scenario", "call-confirm", "call-cancel"]) byId(id).disabled = busy;
  byId("call-preview-contact").textContent = review?.contact ?? "";
  byId("call-preview-purpose").textContent = review?.purpose ?? "";
  byId("call-preview-scenario").textContent = review ? translate(callScenarios.outbound[review.scenario]) : "";
  byId("call-result-title").textContent = result ? translate(callOutcomes[result.state] || "localError") : "";
}

function renderCallScenarios() {
  const select = byId("call-scenario");
  const value = select.value;
  const scenarios = callScenarios[byId("call-direction").value];
  select.replaceChildren(...Object.entries(scenarios).map(([key, label]) => {
    const option = element("option", null, translate(label));
    option.value = key;
    return option;
  }));
  if (Object.hasOwn(scenarios, value)) select.value = value;
}

function renderCallTaskSuggestions() {
  const report = state.calls.result;
  const suggestions = report?.suggestions ?? [];
  byId("call-tasks-panel").hidden = !suggestions.length;
  byId("call-tasks").replaceChildren(...suggestions.map((item, index) => {
    const row = element("li", "call-task-item");
    row.append(element("span", null, `L${item.line} · ${item.title}`));
    const save = element("button", "button", translate("callTaskSave"));
    save.type = "button";
    save.addEventListener("click", () => openConfirmation("calls", report.task_review, index, item));
    row.append(save);
    return row;
  }));
}

function callHistoryFilters() {
  const params = new URLSearchParams();
  const direction = byId("call-history-direction").value;
  const consent = byId("call-history-consent").value;
  if (direction) params.set("direction", direction);
  if (consent) params.set("consent", consent);
  if (byId("call-history-tasks").checked) params.set("has_tasks", "1");
  return params;
}

function renderCallMetrics() {
  const { pending, status, count } = state.callMetrics;
  byId("call-metrics-export").disabled = Boolean(pending);
  const message = byId("call-metrics-status");
  message.hidden = !status;
  message.textContent = status ? translate(status, count) : "";
}

async function exportCallMetrics() {
  const metrics = state.callMetrics;
  const pending = {};
  Object.assign(metrics, { pending, status: "loading", count: 0 });
  renderCallMetrics();
  try {
    const filters = callHistoryFilters();
    const result = await request(filters.size ? `/api/calls/metrics?${filters}` : "/api/calls/metrics");
    if (metrics.pending !== pending) return;
    if (result.count === 0) {
      metrics.status = "callMetricsEmpty";
    } else {
      downloadFile(new Blob([result.csv], { type: "text/csv;charset=utf-8" }), "kira-simulated-calls.csv");
      metrics.count = result.count;
      metrics.status = "callMetricsReady";
    }
  } catch {
    if (metrics.pending === pending) metrics.status = "callMetricsFailed";
  } finally {
    if (metrics.pending === pending) {
      metrics.pending = null;
      renderCallMetrics();
    }
  }
}

function renderCallHistory() {
  renderCallMetrics();
  const { calls, next, pending, loaded, failed } = state.callHistory;
  const status = byId("call-history-status");
  const empty = callHistoryFilters().size ? "callHistoryNoMatches" : "callHistoryEmpty";
  let message = "";
  if (failed) message = "callHistoryError";
  else if (!calls.length && pending) message = "loading";
  else if (!calls.length && loaded) message = empty;
  status.textContent = message ? translate(message) : "";
  status.hidden = !message;
  const more = byId("call-history-more");
  more.hidden = next === null && !failed;
  more.disabled = Boolean(pending);
  more.textContent = translate(failed ? "callHistoryRetry" : "callHistoryMore");
  byId("call-history-list").replaceChildren(...calls.map((call) => {
    const item = element("li", "call-history-item");
    const direction = translate(call.direction === "outbound" ? "callOutbound" : "callInbound");
    item.append(element("strong", null, `${direction} · ${translate(callOutcomes[call.outcome])}`));
    const date = element("time", "muted", displayDate(call.started_at));
    date.dateTime = call.started_at;
    const details = element("p", "muted");
    details.append(date, ` · ${translate(callScenarios[call.direction][call.scenario])}`);
    item.append(details, element("p", null, `${translate("callHistoryConsent")} · ${translate(callConsents[call.consent])}`));
    if (call.tasks.length) {
      const tasks = element("ul", "call-history-tasks");
      tasks.append(...call.tasks.map(({ title, created }) => element("li", null,
        created ? title : `${title} · ${translate("callHistoryReused")}`)));
      item.append(element("p", "muted", translate("callHistoryTasks")), tasks);
    } else item.append(element("p", "muted", translate("callHistoryNoTasks")));
    return item;
  }));
}

async function loadCallHistory(before = null) {
  const history = state.callHistory;
  if (before === null) Object.assign(state.callMetrics, { pending: null, status: null, count: 0 });
  const pending = {};
  history.pending = pending;
  history.failed = false;
  renderCallHistory();
  try {
    const params = callHistoryFilters();
    if (before !== null) params.set("before", before);
    const result = await request(params.size ? `/api/calls/history?${params}` : "/api/calls/history");
    if (history.pending !== pending) return;
    history.calls = before === null ? result.calls : [...history.calls, ...result.calls];
    history.next = result.next_before;
    history.loaded = true;
  } catch {
    if (history.pending !== pending) return;
    history.failed = true;
  } finally {
    if (history.pending === pending) {
      history.pending = null;
      renderCallHistory();
    }
  }
}

function setCallResult(response = null) {
  const player = byId("call-player");
  if (state.calls.audioUrl) {
    player.pause();
    player.removeAttribute("src");
    player.load();
    URL.revokeObjectURL(state.calls.audioUrl);
    state.calls.audioUrl = null;
  }
  const { wav, ...report } = response ?? {};
  if (wav) {
    const bytes = Uint8Array.from(atob(wav), (character) => character.charCodeAt(0));
    state.calls.audioUrl = URL.createObjectURL(new Blob([bytes], { type: "audio/wav" }));
    player.src = state.calls.audioUrl;
  }
  player.hidden = !wav;
  state.calls.result = response ? report : null;
  byId("call-result").hidden = !response;
  byId("call-transcript-panel").open = false;
  const sections = {
    transcript: report.transcript ?? [],
    summary: (report.summary ?? []).map(({ line, text }) => `L${line} · ${text}`),
  };
  for (const [name, entries] of Object.entries(sections)) {
    byId(`call-${name}-panel`).hidden = !entries.length;
    byId(`call-${name}`).replaceChildren(...entries.map((entry) => element("li", null, entry)));
  }
  renderCallTaskSuggestions();
  renderCallControls();
}

async function submitSimulatedCall(event) {
  event.preventDefault();
  const call = state.calls;
  if (call.busy || call.review) return;
  const outbound = byId("call-direction").value === "outbound";
  const body = { scenario: byId("call-scenario").value };
  call.busy = true;
  notice("call-notice", outbound ? null : "callPreparing");
  renderCallControls();
  try {
    if (outbound) {
      call.review = await request("/api/calls/outbound/preview", body);
      notice("call-confirm-notice", null);
    } else {
      setCallResult();
      setCallResult(await request("/api/calls/inbound", body));
      notice("call-notice", null);
    }
  } catch (error) {
    notice("call-notice", error.message, true);
  } finally {
    call.busy = false;
    renderCallControls();
    if (!outbound) void loadCallHistory();
  }
  if (call.review) {
    if (state.view !== "calls") {
      await cancelCallReview();
      return;
    }
    callDialog.showModal();
    byId("call-cancel").focus();
  }
}

function closeCallReview() {
  state.calls.review = null;
  callDialog.close();
  notice("call-confirm-notice", null);
}

async function cancelCallReview() {
  const call = state.calls;
  if (!call.review || call.busy) return;
  call.busy = true;
  renderCallControls();
  try {
    await request("/api/calls/outbound/cancel", { review: call.review.review });
    notice("call-notice", "callCancelled");
  } catch (error) {
    notice("call-notice", error.message === "callReviewExpired" ? "callCancelled" : error.message,
      error.message !== "callReviewExpired");
  } finally {
    call.busy = false;
    closeCallReview();
    renderCallControls();
    if (state.view === "calls") byId("call-start").focus();
  }
}

async function confirmSimulatedDial() {
  const call = state.calls;
  if (!call.review || call.busy) return;
  call.busy = true;
  notice("call-confirm-notice", "callPreparing");
  setCallResult();
  try {
    const result = await request("/api/calls/outbound/confirm", { review: call.review.review, confirmed: true });
    closeCallReview();
    setCallResult(result);
  } catch (error) {
    if (error.message === "callEngineBusy") notice("call-confirm-notice", error.message, true);
    else {
      closeCallReview();
      notice("call-notice", error.message, true);
    }
  } finally {
    call.busy = false;
    renderCallControls();
    void loadCallHistory();
    if (!callDialog.open) byId("call-start").focus();
  }
}

function renderCalendar() {
  const { connected, busy, period, window, events } = state.calendar;
  byId("connect-calendar").hidden = connected;
  byId("connect-calendar").disabled = busy;
  for (const id of ["refresh-calendar", "disconnect-calendar"]) {
    byId(id).hidden = !connected;
    byId(id).disabled = busy;
  }
  for (const value of ["today", "week"]) {
    const button = byId(`calendar-${value}`);
    button.disabled = busy;
    button.setAttribute("aria-pressed", String(value === period));
  }
  const locale = language === "es" ? "es-MX" : "en-US";
  const label = byId("calendar-window");
  label.hidden = !window;
  label.textContent = window
    ? `${calendarCivilRange(window.first, window.stop, locale)} · ${Intl.DateTimeFormat().resolvedOptions().timeZone}` : "";
  const list = byId("calendar-events");
  list.replaceChildren();
  if (!events.length) {
    if (state.notices["calendar-notice"]?.key === "calendarPartial") return;
    const key = busy ? "loading" : !connected ? "calendarStart" : window ? "calendarEmpty" : "calendarReady";
    list.append(element("li", "empty", translate(key)));
    return;
  }
  for (const event of [...events].sort(calendarEventOrder)) {
    const row = element("li", "calendar-event");
    const title = element("strong", "row-title", event.title || translate("calendarUntitled"));
    const times = calendarEventTimes(event, locale);
    const time = element("span", "row-date", event.all_day ? `${translate("calendarAllDay")} · ${times}` : times);
    row.append(title, time);
    list.append(row);
  }
}

async function calendarOperation(action) {
  const calendar = state.calendar;
  if (calendar.busy) return;
  calendar.busy = true;
  calendar.statusChecked = true;
  calendar.window = null;
  calendar.events = [];
  notice("calendar-notice", action === "connect" ? "calendarConsent" : null);
  renderCalendar();
  try {
    if (action === "connect" || action === "disconnect") {
      calendar.connected = (await request(`/api/calendar/${action}`, {})).connected;
    }
    if (calendar.connected) {
      notice("calendar-notice", null);
      const window = calendarWindow(calendar.period);
      const result = await request("/api/calendar/events", window);
      calendar.window = window;
      calendar.events = result.events;
      if (result.incomplete) notice("calendar-notice", "calendarPartial");
    }
  } catch (error) {
    if (["calendarExpired", "calendarDisconnected"].includes(error.message)) calendar.connected = false;
    notice("calendar-notice", error.message, true);
  } finally {
    calendar.busy = false;
    renderCalendar();
  }
}

async function selectCalendarPeriod(period) {
  const calendar = state.calendar;
  if (calendar.busy) return;
  calendar.period = period;
  if (calendar.connected) await calendarOperation("events");
  else renderCalendar();
}

function renderGmail() {
  const connect = byId("connect-gmail");
  const disconnect = byId("disconnect-gmail");
  const list = byId("gmail-list");
  const latest = state.gmail.messages[0];
  byId("home-gmail").disabled = state.gmailBusy;
  byId("home-gmail-title").textContent = latest ? latest.subject || translate("noSubject") : translate("openGmail");
  byId("home-gmail-detail").textContent = latest
    ? `${translate("latestMail")} · ${latest.sender || translate("noSender")}`
    : translate(state.gmail.connected ? "gmailEmpty" : "gmailStart");
  connect.textContent = translate(state.gmail.connected ? "refresh" : "connect");
  connect.disabled = state.gmailBusy;
  disconnect.hidden = !state.gmail.connected;
  disconnect.disabled = state.gmailBusy;
  list.replaceChildren();
  if (!state.gmail.messages.length) {
    const label = state.gmailBusy ? "loading" : state.gmail.connected ? "gmailEmpty" : "gmailStart";
    list.append(element("p", "empty", translate(label)));
  }
  for (const item of state.gmail.messages) {
    const button = element("button", "mail-row");
    button.type = "button";
    button.disabled = state.gmailBusy;
    button.setAttribute("aria-pressed", String(state.selected === item.id));
    button.append(element("span", "mail-subject", item.subject || translate("noSubject")),
      element("span", "mail-meta", item.sender || translate("noSender")));
    if (item.received) button.append(element("span", "mail-meta", displayDate(item.received)));
    button.addEventListener("click", () => openMessage(item.id));
    list.append(button);
  }
  renderReview();
}

async function gmailOperation(path, id) {
  if (state.gmailBusy) return;
  state.gmailBusy = true;
  state.review = null;
  state.selected = id || null;
  notice("gmail-notice", path === "connect" && !state.gmail.connected ? "gmailConsent" : null);
  renderGmail();
  try {
    const data = await request(`/api/gmail/${path}`, id ? { id } : {});
    if (path === "review") state.review = data;
    else state.gmail = data;
    notice("gmail-notice", null);
  } catch (error) {
    if (error.message === "gmailUnavailable") state.gmail = { connected: false, messages: [] };
    notice("gmail-notice", error.message, true);
  } finally {
    state.gmailBusy = false;
    renderGmail();
  }
}

function openMessage(id) { gmailOperation("review", id); }

const gmailReplyDialog = byId("gmail-reply-dialog");

function renderGmailReply() {
  const reply = state.gmailReply;
  if (!reply) return;
  const { preview, busy, finished } = reply;
  byId("gmail-reply-editor").hidden = Boolean(preview || finished);
  byId("gmail-reply-preview").hidden = !preview;
  byId("gmail-reply-body").disabled = busy;
  byId("gmail-reply-review").hidden = Boolean(preview || finished);
  byId("gmail-reply-edit").hidden = !preview || finished;
  byId("gmail-reply-send").hidden = !preview || finished;
  for (const key of ["review", "edit", "send", "cancel"]) byId(`gmail-reply-${key}`).disabled = busy;
  byId("gmail-reply-cancel").textContent = translate(finished ? "gmailReplyDismiss" : "gmailReplyClose");
  for (const [key, field] of [["from", "sender"], ["to", "recipient"], ["subject", "subject"], ["text", "body"]]) {
    byId(`gmail-reply-${key}`).textContent = preview?.[field] || "";
  }
}

function openGmailReply() {
  if (state.gmailBusy || !state.review || gmailReplyDialog.open) return;
  state.gmailReply = { review: state.review.review, preview: null, busy: false, finished: false };
  byId("gmail-reply-body").value = "";
  notice("gmail-reply-notice", null);
  renderGmailReply();
  gmailReplyDialog.showModal();
  byId("gmail-reply-body").focus();
}

async function prepareGmailReply(event) {
  event.preventDefault();
  const reply = state.gmailReply;
  if (!reply || reply.busy || reply.preview || reply.finished) return;
  const body = byId("gmail-reply-body").value;
  reply.busy = true;
  notice("gmail-reply-notice", "gmailReplyChecking");
  renderGmailReply();
  try {
    reply.preview = await request("/api/gmail/reply/preview", { review: reply.review, body });
    notice("gmail-reply-notice", null);
  } catch (error) {
    reply.finished = ["gmailSendUnknown", "gmailSendAlready", "gmailSendIneligible", "gmailSendExpired"].includes(error.message);
    notice("gmail-reply-notice", error.message, true);
  } finally {
    reply.busy = false;
    renderGmailReply();
    if (reply.preview) byId("gmail-reply-review-heading").focus();
  }
}

async function leaveGmailReply(edit = false) {
  const reply = state.gmailReply;
  if (!reply || reply.busy) return;
  if (!reply.preview || reply.finished) {
    gmailReplyDialog.close();
    return;
  }
  reply.busy = true;
  renderGmailReply();
  try {
    await request("/api/gmail/reply/cancel", { confirmation: reply.preview.confirmation });
  } catch (error) {
    if (error.message !== "gmailSendExpired") {
      notice("gmail-reply-notice", error.message, true);
      return;
    }
  } finally {
    reply.busy = false;
    renderGmailReply();
  }
  reply.preview = null;
  if (edit) {
    notice("gmail-reply-notice", null);
    renderGmailReply();
    byId("gmail-reply-body").focus();
  } else gmailReplyDialog.close();
}

async function confirmGmailReply() {
  const reply = state.gmailReply;
  if (!reply?.preview || reply.busy || reply.finished) return;
  reply.busy = true;
  notice("gmail-reply-notice", "gmailReplySending");
  renderGmailReply();
  try {
    await request("/api/gmail/reply/confirm", { confirmation: reply.preview.confirmation, confirmed: true });
    gmailReplyDialog.close();
    notice("gmail-notice", "gmailReplySent");
  } catch (error) {
    const definite = ["gmailSendExpired", "gmailSendPermission", "gmailSendRejected", "gmailSendAlready", "gmailSendAccount"];
    const key = definite.includes(error.message) ? error.message : "gmailSendUnknown";
    reply.finished = key === "gmailSendUnknown" || key === "gmailSendAlready";
    if (!reply.finished) reply.preview = null;
    notice("gmail-reply-notice", key, true);
  } finally {
    reply.busy = false;
    renderGmailReply();
  }
}

byId("gmail-reply-form").addEventListener("submit", prepareGmailReply);
byId("gmail-reply-edit").addEventListener("click", () => void leaveGmailReply(true));
byId("gmail-reply-cancel").addEventListener("click", () => void leaveGmailReply());
byId("gmail-reply-send").addEventListener("click", confirmGmailReply);
gmailReplyDialog.addEventListener("cancel", (event) => {
  event.preventDefault();
  void leaveGmailReply();
});
gmailReplyDialog.addEventListener("close", () => {
  if (gmailReplyDialog.open) return;
  state.gmailReply = null;
  byId("gmail-reply-body").value = "";
  for (const key of ["from", "to", "subject", "text"]) byId(`gmail-reply-${key}`).textContent = "";
  byId("open-gmail-reply")?.focus();
});

function openConfirmation(source, review, index, item) {
  if (!review || !item || state.saving || dialog.open) return;
  state.confirmation = { source, review, index, item };
  notice("confirm-notice", null);
  renderConfirmation();
  dialog.showModal();
}

function renderConfirmation() {
  if (!state.confirmation) return;
  const { source, item } = state.confirmation;
  const fromCall = source === "calls";
  byId("confirm-task").textContent = item.title;
  byId("confirm-date").textContent = fromCall && item.deadline ? translate("callTextDeadline") : deadlineLabel(item);
  const evidence = byId("confirm-evidence");
  evidence.hidden = !fromCall;
  evidence.textContent = fromCall ? `L${item.line} · ${item.evidence}` : "";
  byId("confirm-save").disabled = state.saving;
  byId("cancel-save").disabled = state.saving;
}

byId("confirm-save").addEventListener("click", async () => {
  if (state.saving || !state.confirmation) return;
  const { source, review, index } = state.confirmation;
  const fromCall = source === "calls";
  state.saving = true;
  renderConfirmation();
  try {
    const result = await request(fromCall ? "/api/calls/tasks/save" : "/api/gmail/save", { review, index, confirmed: true });
    dialog.close();
    notice(fromCall ? "call-notice" : "gmail-notice", result.created ? "saved" : "alreadySaved");
    if (fromCall) void loadCallHistory();
    await loadTasks();
  } catch (error) {
    notice("confirm-notice", error.message, true);
  } finally {
    state.saving = false;
    renderConfirmation();
  }
});
byId("cancel-save").addEventListener("click", () => dialog.close());
dialog.addEventListener("cancel", (event) => { if (state.saving) event.preventDefault(); });
dialog.addEventListener("close", () => {
  if (!dialog.open) state.confirmation = null;
});

function renderLanguage() {
  document.documentElement.lang = language;
  document.title = translate("brand");
  for (const node of textNodes) node.textContent = translate(node.dataset.text);
  for (const node of document.querySelectorAll("[data-aria]")) node.setAttribute("aria-label", translate(node.dataset.aria));
  for (const node of document.querySelectorAll("[data-placeholder]")) node.placeholder = translate(node.dataset.placeholder);
  const toggle = byId("language");
  toggle.textContent = language === "es" ? "English" : "Español";
  toggle.lang = language === "es" ? "en" : "es";
  byId("overview-date").textContent = new Intl.DateTimeFormat(language === "es" ? "es-MX" : "en-US", {
    weekday: "long", day: "numeric", month: "long",
  }).format(new Date());
  setView(state.view);
  renderVoice();
  renderChat();
  renderNotices();
  renderTasks();
  renderGmail();
  renderGmailReply();
  renderCalendar();
  renderConfirmation();
  renderImage();
  renderDiagnostics();
  renderReminder();
  renderAppointment();
  renderCallScenarios();
  renderCallControls();
  renderCallTaskSuggestions();
  renderCallHistory();
}

byId("language").addEventListener("click", () => {
  language = language === "es" ? "en" : "es";
  writeStorage("localStorage", "assistant-language", language);
  renderLanguage();
});
byId("call-direction").addEventListener("change", () => {
  renderCallScenarios();
  renderCallControls();
});
byId("call-form").addEventListener("submit", submitSimulatedCall);
byId("call-cancel").addEventListener("click", cancelCallReview);
byId("call-confirm").addEventListener("click", confirmSimulatedDial);
byId("call-metrics-export").addEventListener("click", exportCallMetrics);
byId("call-history-filters").addEventListener("change", () => {
  Object.assign(state.callHistory, { calls: [], next: null, loaded: false });
  void loadCallHistory();
});
byId("call-history-more").addEventListener("click", () => {
  const history = state.callHistory;
  void loadCallHistory(history.failed ? null : history.next);
});
callDialog.addEventListener("cancel", (event) => {
  event.preventDefault();
  void cancelCallReview();
});
tabs.forEach((tab, index) => {
  tab.addEventListener("click", () => setView(tab.dataset.view, true));
  tab.addEventListener("keydown", (event) => {
    const destination = {
      ArrowLeft: (index + tabs.length - 1) % tabs.length,
      ArrowRight: (index + 1) % tabs.length,
      Home: 0,
      End: tabs.length - 1,
    }[event.key];
    if (typeof destination !== "number" || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    setView(tabs[destination].dataset.view, true);
  });
});
for (const button of document.querySelectorAll("[data-go]")) {
  button.addEventListener("click", () => setView(button.dataset.go, true));
}
byId("home-gmail").addEventListener("click", () => {
  setView("gmail", true);
  const latest = state.gmail.messages[0];
  if (latest) openMessage(latest.id);
});
byId("voice-action").addEventListener("click", () => {
  if (state.voiceStage === "listening") void finishCapture(state.capture);
  else void startCapture();
});
byId("voice-cancel").addEventListener("click", cancelCapture);
byId("voice-review").addEventListener("click", () => openChatDraft(state.transcript?.text || ""));
byId("image-file").addEventListener("change", () => {
  discardImageSnapshot();
  setFilePreview(byId("image-file").files[0]);
  clearImageResult();
  clearImageAnswer();
  renderImage();
});
byId("image-capture").addEventListener("click", captureImage);
byId("image-discard").addEventListener("click", () => {
  discardImageSnapshot();
  renderImage();
  byId("image-capture").focus();
});
byId("image-language").addEventListener("change", (event) => {
  state.imageLanguage = event.target.value;
});
byId("image-form").addEventListener("submit", readImage);
byId("image-question-form").addEventListener("submit", askImage);
byId("image-question").addEventListener("input", () => {
  clearImageAnswer();
  renderImage();
});
byId("image-stop").addEventListener("click", stopImageQuestion);
byId("image-text").addEventListener("input", renderChatControls);
byId("image-chat").addEventListener("click", () => {
  const text = byId("image-text");
  openChatDraft(text.value.slice(text.selectionStart, text.selectionEnd).trim() || text.value);
});
byId("chat-draft").addEventListener("input", () => {
  if (!byId("chat-draft").value.trim()) state.chatImported = false;
  state.chatPreview = "";
  state.chatStatus = null;
  renderChatPreview();
  renderChatControls();
});
byId("chat-form").addEventListener("submit", sendChat);
byId("appointment-form").addEventListener("submit", (event) => {
  event.preventDefault();
  reviewAppointment();
});
byId("appointment-edit").addEventListener("click", () => {
  if (!state.appointment?.review) return;
  state.appointment.review = null;
  state.appointment.calendarIdentity = null;
  notice("appointment-status", null);
  renderAppointment();
  byId("appointment-title").focus();
});
byId("appointment-download").addEventListener("click", downloadAppointment);
byId("appointment-discard").addEventListener("click", () => appointmentDialog.close());
appointmentDialog.addEventListener("close", () => {
  if (appointmentDialog.open) return;
  state.appointment = null;
  byId("appointment-form").reset();
  notice("appointment-status", null);
  renderAppointment();
  byId("chat-draft").focus();
});
byId("reminder-form").addEventListener("submit", (event) => {
  event.preventDefault();
  void reviewReminder();
});
byId("reminder-save").addEventListener("click", () => finishReminder("confirm"));
byId("reminder-edit").addEventListener("click", () => finishReminder("edit"));
byId("reminder-cancel").addEventListener("click", () => finishReminder("cancel"));
reminderDialog.addEventListener("cancel", (event) => {
  event.preventDefault();
  void finishReminder("cancel");
});
byId("chat-stop").addEventListener("click", stopChat);
byId("chat-reset").addEventListener("click", () => {
  if (state.chatRun || state.chatToolBusy) return;
  stopSpeech();
  stopChatAudio();
  state.speechStatus = null;
  state.chatTurns = [];
  state.chatPreview = "";
  state.chatStatus = null;
  showWebSummary();
  showDocumentMatches();
  renderChat();
  byId("chat-draft").focus();
});
byId("speech-language").addEventListener("change", (event) => {
  state.speechLanguage = event.target.value;
});
byId("speech-stop").addEventListener("click", stopSpeech);
window.addEventListener("pagehide", () => {
  const pending = state.reminder;
  if (pending?.review && !pending.busy) {
    void request("/api/chat/reminders/cancel", { review: pending.review.review }, { keepalive: true }).catch(() => {});
  }
  const run = state.chatRun;
  if (run) {
    void cancelChat(run);
    run.controller.abort();
  }
  stopSpeech();
  stopChatAudio();
  cancelCapture();
  cancelImageCapture();
  stopImageQuestion();
  discardImageSnapshot();
  byId("image-file").value = "";
  setFilePreview(null);
  clearImageAnswer();
  renderImage();
});
byId("task-filter").addEventListener("change", renderTasks);
byId("refresh-tasks").addEventListener("click", loadTasks);
byId("diagnostics-check").addEventListener("click", () => checkDiagnostics());
byId("diagnostics-run").addEventListener("click", () => checkDiagnostics(true));
byId("connect-gmail").addEventListener("click", () => gmailOperation("connect"));
byId("disconnect-gmail").addEventListener("click", () => gmailOperation("disconnect"));
byId("connect-calendar").addEventListener("click", () => calendarOperation("connect"));
byId("refresh-calendar").addEventListener("click", () => calendarOperation("events"));
byId("disconnect-calendar").addEventListener("click", () => calendarOperation("disconnect"));
byId("calendar-today").addEventListener("click", () => selectCalendarPeriod("today"));
byId("calendar-week").addEventListener("click", () => selectCalendarPeriod("week"));

renderLanguage();
loadTasks();
request("/api/calendar").then((data) => {
  if (!state.calendar.statusChecked) {
    state.calendar.statusChecked = true;
    state.calendar.connected = data.connected;
    renderCalendar();
  }
}).catch((error) => {
  if (!state.calendar.statusChecked) notice("calendar-notice", error.message, true);
});
request("/api/gmail").then((data) => {
  if (!state.gmailBusy) {
    state.gmail = data;
    renderGmail();
  }
})
  .catch((error) => notice("gmail-notice", error.message, true));
