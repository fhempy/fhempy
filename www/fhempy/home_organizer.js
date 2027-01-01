/* Rooms (fhempy home_organizer): the devices on the left, the rooms always
   visible on the right (at the bottom on a phone). Tap one or many devices,
   tap the room, done. The page changes at once and saves in the background,
   everything can be taken back. */
/* global FW_cmd, FW_longpoll, FW_pollConn, FW_root, FW_widgets, fhempyPageApi, $ */
function fhempyRooms(device) {
  "use strict";
  // every text as [German, English]
  var TEXTS = {
    title: ["Räume einrichten", "Set up rooms"],
    loading: ["Lädt …", "Loading …"],
    failed: ["Die Räume konnten nicht geladen werden. Bitte die Seite neu laden.", "The rooms could not be loaded. Please reload the page."],
    old: ["Diese Seite ist neuer als das laufende fhempy. Bitte fhempy aktualisieren, dann die Seite neu laden.",
      "This page is newer than the running fhempy. Please update fhempy, then reload the page."],
    progress: ["{n} von {a} Geräten haben einen Raum", "{n} of {a} devices have a room"],
    saving: ["Speichert …", "Saving …"],
    undo: ["Rückgängig", "Undo"],
    search: ["Gerät suchen …", "Search device …"],
    without: ["Ohne Raum", "Without room"],
    all: ["Alle", "All"],
    noRoom: ["Braucht keinen Raum", "Needs no room"],
    help: ["Ein oder mehrere Geräte antippen, dann den Raum antippen. Mit der Maus kannst du sie auch auf den Raum ziehen. Lange drücken zeigt Readings und Attribute.", "Tap one or more devices, then tap the room. With a mouse you can also drag them onto the room. Press and hold shows readings and attributes."],
    selectAll: ["Alle {n} auswählen", "Select all {n}"],
    deselect: ["Auswahl aufheben", "Clear selection"],
    suggestions: ["Vorschläge", "Suggestions"],
    accept: ["Alle Vorschläge übernehmen ({n})", "Accept all suggestions ({n})"],
    toRoom: ["Nach {r}", "To {r}"],
    wrong: ["Vorschlag passt nicht", "Suggestion doesn't fit"],
    rest: ["Noch offen", "Still open"],
    done: ["Alle Geräte haben einen Raum.", "Every device has a room."],
    nothing: ["Kein Gerät gefunden.", "No device found."],
    empty: ["Noch kein Gerät in diesem Raum.", "No device in this room yet."],
    rooms: ["Räume im Haus", "Rooms of the home"],
    chosen: ["{n} Geräte kommen nach …", "Put {n} devices into …"],
    chosen1: ["{d} kommt nach …", "Put {d} into …"],
    chosenGroup: ["{n} Geräte in Gruppen …", "{n} devices into groups …"],
    chosenGroup1: ["{d}: Gruppen", "{d}: groups"],
    newGroup: ["Neue Gruppe", "New group"],
    groupName: ["Name der Gruppe", "Name of the group"],
    grouped: ["{d} → {r}", "{d} → {r}"],
    ungrouped: ["{d} nicht mehr in {r}", "{d} no longer in {r}"],
    isRoomAlready: ["{r} ist ein Raum, keine technische Gruppe", "{r} is a room, no technical group"],
    newRoom: ["Neuer Raum", "New room"],
    newName: ["Name des Raums", "Name of the room"],
    ok: ["OK", "OK"],
    cancel: ["Abbrechen", "Cancel"],
    takeOut: ["Aus dem Raum nehmen", "Take out of the room"],
    needsRoom: ["Braucht doch einen Raum", "Needs a room after all"],
    keys: ["Tastatur: Anfang des Raums tippen, dann Enter. Umschalt + Klick wählt einen Bereich.",
      "Keyboard: type the start of the room, then Enter. Shift + click selects a range."],
    keysGroup: ["Tippen ordnet zu, nochmals tippen nimmt wieder heraus. Andere Gruppen bleiben.", "Tap to put in, tap again to take out. Other groups stay."],
    readings: ["Readings", "Readings"],
    attributes: ["Attribute", "Attributes"],
    noneOf: ["Keine", "None"],
    noInfo: ["FHEM hat nicht geantwortet.", "FHEM didn't answer."],
    choose: ["Auswählen", "Select"],
    devicePage: ["Geräteseite", "Device page"],
    rename: ["Umbenennen", "Rename"],
    isGroup: ["Ist kein Raum", "Is no room"],
    remove: ["Leeren Raum entfernen", "Remove empty room"],
    ask: ["Ist das ein Raum im Haus?", "Is this a room of the home?"],
    more: ["noch {n} weitere", "{n} more"],
    yes: ["Ja, Raum", "Yes, a room"],
    no: ["Nein", "No"],
    groups: ["Technische Gruppen", "Technical groups"],
    groupsHelp: ["Zigbee, Logs und Ähnliches sind Gruppen, keine Räume. Die Geräte bleiben darin, auch wenn sie einen Raum bekommen. Das Dashboard zeigt nur die Räume.",
      "Zigbee, logs and the like are groups, no rooms. The devices stay in them when they get a room. The dashboard only shows the rooms."],
    isRoom: ["Ist ein Raum", "Is a room"],
    devices: ["{n} Geräte", "{n} devices"],
    device: ["1 Gerät", "1 device"],
    moved: ["{d} → {r}", "{d} → {r}"],
    movedOut: ["{d} aus dem Raum genommen", "{d} taken out of the room"],
    markedNo: ["{d}: braucht keinen Raum", "{d}: needs no room"],
    markedYes: ["{d}: braucht einen Raum", "{d}: needs a room"],
    undone: ["Rückgängig gemacht", "Undone"],
    accepted: ["{d} in ihre Räume verteilt", "{d} put into their rooms"],
    identify: ["Zeigen, welches Gerät das ist", "Show which device this is"],
    showing: ["{d} meldet sich", "{d} shows itself"],
    askSwitch: ["{d} schaltet kurz um, auch was daran hängt.", "{d} switches briefly, with everything connected to it."],
    doSwitch: ["Umschalten", "Switch"],
    values: { on: ["an", "on"], off: ["aus", "off"], open: ["offen", "open"], closed: ["zu", "closed"], tilted: ["gekippt", "tilted"],
      occupied: ["Bewegung", "motion"], quiet: ["keine Bewegung", "no motion"], alarm: ["Alarm", "alarm"], ok: ["kein Alarm", "no alarm"],
      locked: ["versperrt", "locked"], unlocked: ["entsperrt", "unlocked"], playing: ["spielt", "playing"], target: ["Soll", "target"],
      openAt: ["offen", "open"], unreachable: ["nicht erreichbar", "not reachable"] },
    kinds: { light: ["Licht", "Lights"], power: ["Schalter", "Switches"], climate: ["Klima", "Climate"], blind: ["Rollos", "Blinds"],
      sensor: ["Sensoren", "Sensors"], media: ["Musik & TV", "Media"], other: ["Sonstige", "Other"] },
    why: { sibling: ["gehört zu einem Gerät in diesem Raum", "belongs to a device in this room"], same: ["ein Gerät mit diesem Namen ist in diesem Raum", "a device with this name is in this room"],
      name: ["am Namen erkannt", "recognized by the name"], word: ["ähnlich benannte Geräte sind in diesem Raum", "devices with similar names are in this room"] },
    reasons: { user: ["von dir festgelegt", "set by you"], system: ["von FHEM", "by FHEM"], module: ["Name eines Modultyps", "name of a module type"],
      name: ["am Namen erkannt", "recognized by the name"], logic: ["nur Logik und Gateways", "only logic and gateways"],
      overlap: ["die Geräte sind auch in echten Räumen", "its devices are in real rooms too"], guess: ["vermutet", "guessed"] }
  };
  // Material Symbols by Google, Apache License 2.0 (the same as in Fresh UI)
  var ICONS = {
    light: "M422.5-103.5Q399-127 399-161h162q0 34-23.5 57.5T480-80q-34 0-57.5-23.5ZM348-223q-13 0-21.5-8.5T318-253q0-13 8.5-21.5T348-283h264q13 0 21.5 8.5T642-253q0 13-8.5 21.5T612-223H348Zm-25-121q-66-43-104.5-107.5T180-597q0-122 89-211t211-89q122 0 211 89t89 211q0 81-38 145.5T637-344H323Zm22-60h271q48-32 76-83t28-110q0-99-70.5-169.5T480-837q-99 0-169.5 70.5T240-597q0 59 28 110t77 83Zm135 0Z",
    blind: "M160-180v-600q0-24.75 17.63-42.38Q195.25-840 220-840h520q24.75 0 42.38 17.62Q800-804.75 800-780v600h50q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H110q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32Q97.25-180 110-180h50Zm60-495h355v-105H220v105Zm0 165h355v-105H220v105Zm0 330h520v-270H635v88q14 8 22 21.5t8 30.5q0 24.86-17.6 42.43T604.9-250q-24.9 0-42.4-17.57T545-310q0-17 8-30.5t22-21.5v-88H220v270Zm415-495h105v-105H635v105Zm0 165h105v-105H635v105Z",
    thermostat: "M553-580q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h170q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H553Zm0-120q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h260q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H553ZM167-174.24Q114-227.47 114-303q0-48 24-90.5t66-68.5v-286q0-38.33 26.76-65.17 26.77-26.83 65-26.83Q334-840 361-813.17q27 26.84 27 65.17v286q42 26 66 68.5t24 90.5q0 75.53-53 128.76Q372-121 296-121t-129-53.24ZM174-303h244q0-40-19-71.5T348-420l-20-9v-319q0-13.6-9.2-22.8-9.2-9.2-22.8-9.2-13.6 0-22.8 9.2-9.2 9.2-9.2 22.8v319l-20 9q-32 14-51 46t-19 71Z",
    switch: "M280-240q-100 0-170-70T40-480q0-100 70-170t170-70h400q100 0 170 70t70 170q0 100-70 170t-170 70H280Zm0-60h400q75 0 127.5-52.5T860-480q0-75-52.5-127.5T680-660H280q-75 0-127.5 52.5T100-480q0 75 52.5 127.5T280-300Zm472.5-108.5Q782-438 782-480t-29.5-71.5Q723-581 681-581t-71.5 29.5Q580-522 580-480t29.5 71.5Q639-379 681-379t71.5-29.5ZM480-480Z",
    outlet: "M360.18-490q12.82 0 21.32-8.63 8.5-8.62 8.5-21.37v-120q0-12.75-8.68-21.38-8.67-8.62-21.5-8.62-12.82 0-21.32 8.62-8.5 8.63-8.5 21.38v120q0 12.75 8.68 21.37 8.67 8.63 21.5 8.63ZM440-250h80q12.75 0 21.38-8.63Q550-267.25 550-280v-40q0-28.88-20.59-49.44T479.91-390q-28.91 0-49.41 20.56Q410-348.88 410-320v40q0 12.75 8.63 21.37Q427.25-250 440-250Zm160.18-240q12.82 0 21.32-8.63 8.5-8.62 8.5-21.37v-120q0-12.75-8.68-21.38-8.67-8.62-21.5-8.62-12.82 0-21.32 8.62-8.5 8.63-8.5 21.38v120q0 12.75 8.68 21.37 8.67 8.63 21.5 8.63ZM480.27-80q-82.74 0-155.5-31.5Q252-143 197.5-197.5t-86-127.34Q80-397.68 80-480.5t31.5-155.66Q143-709 197.5-763t127.34-85.5Q397.68-880 480.5-880t155.66 31.5Q709-817 763-763t85.5 127Q880-563 880-480.27q0 82.74-31.5 155.5Q817-252 763-197.68q-54 54.31-127 86Q563-80 480.27-80Zm.23-60Q622-140 721-239.5t99-241Q820-622 721.19-721T480-820q-141 0-240.5 98.81T140-480q0 141 99.5 240.5t241 99.5Zm-.5-340Z",
    contact: "M230-90q-24.75 0-42.37-17.63Q170-125.25 170-150v-660q0-24.75 17.63-42.38Q205.25-870 230-870h500q24.75 0 42.38 17.62Q790-834.75 790-810v660q0 24.75-17.62 42.37Q754.75-90 730-90H230Zm0-60h500v-660H230v660Zm390.12-280q20.88 0 35.38-14.62 14.5-14.62 14.5-35.5 0-20.88-14.62-35.38-14.62-14.5-35.5-14.5-20.88 0-35.38 14.62-14.5 14.62-14.5 35.5 0 20.88 14.62 35.38 14.62 14.5 35.5 14.5ZM230-810v660-660Z",
    motion: "M480-520q-50 0-85-35t-35-85q0-50 35-85t85-35q50 0 85 35t35 85q0 50-35 85t-85 35Zm0-60q25 0 42.5-17.5T540-640q0-25-17.5-42.5T480-700q-25 0-42.5 17.5T420-640q0 25 17.5 42.5T480-580ZM240-340v-16q0-26 14-45t46-36q42-22 87-32.5t93-10.5q48 0 93 10.5t87 32.5q32 17 46 36t14 45v16q0 25-17.5 42.5T660-280H300q-25 0-42.5-17.5T240-340Zm147-67q-45 13-87 39v28h360v-28q-42-26-87-39t-93-13q-48 0-93 13Zm284-447q-12-6-17-18t0-24q5-12 17.5-15.5T696-909q69 35 123.5 89.5T909-696q6 12 2 24.5T895-654q-12 5-24 0t-18-17q-30-59-77-106t-105-77Zm-384 1q-60 30-105 75.5T107-672q-6 12-18 17.5t-24 .5q-12-5-16-17.5t2-24.5q35-69 89.5-123.5T264-909q12-6 25-2t18 16q5 12-1.5 24T287-853ZM107-289q30 60 76 105.5T289-107q12 6 17.5 18t.5 24q-5 12-18 16t-25-2q-69-35-123.5-89.5T51-264q-6-12-2-25t16-18q12-5 24 .5t18 17.5Zm746 1q6-12 18-18t24-1q12 5 16 18t-2 25q-35 69-89.5 123.5T696-51q-12 6-24.5 2T654-65q-5-12 0-24t17-18q59-30 105.5-76T853-288ZM480-640Zm93 300h87-360 273Z",
    temperature: "M338.5-138.5Q280-197 280-280q0-51 23-96t68-67v-328q0-45.42 32-77.21Q435-880 480-880t77 31.79q32 31.79 32 77.21v328q45 22 68 67t23 96q0 83-58.5 141.5T480-80q-83 0-141.5-58.5ZM431-515h98v-53h-49v-39h49v-87h-49v-38.5h49V-771q0-20.83-14.12-34.91-14.13-14.09-35-14.09Q459-820 445-805.91q-14 14.08-14 34.91v256Z",
    humidity: "M615.5-264.62q14.5-14.62 14.5-35.5 0-20.88-14.62-35.38-14.62-14.5-35.5-14.5-20.88 0-35.38 14.62-14.5 14.62-14.5 35.5 0 20.88 14.62 35.38 14.62 14.5 35.5 14.5 20.88 0 35.38-14.62ZM378-268q12 0 21-9l204-204q9-9 9-21t-9.05-21q-9.06-9-21.5-9-12.45 0-21.45 9L357-319q-9 8.8-9 20.9 0 12.1 9 21.1 9 9 21 9Zm37.5-196.62q14.5-14.62 14.5-35.5 0-20.88-14.62-35.38-14.62-14.5-35.5-14.5-20.88 0-35.38 14.62-14.5 14.62-14.5 35.5 0 20.88 14.62 35.38 14.62 14.5 35.5 14.5 20.88 0 35.38-14.62ZM251.5-174Q160-268 160-408q0-64 29-127.04 29-63.04 72.5-121t94-108.46Q406-815 450-854q7-6 14.57-8.5t15.5-2.5q7.93 0 15.43 2.5T510-854q44 39 94.62 89.7 50.61 50.7 94 108.5Q742-598 771-535q29 63 29 127 0 140-91.5 234T480-80q-137 0-228.5-94ZM666-216.5q74-76.5 74-191.82 0-78.68-66.5-179.18T480-800Q353-688 286.5-587.5T220-408.32Q220-293 294-216.5T480-140q112 0 186-76.5ZM480-480Z",
    media: "M286.5-163.5Q243-207 243-270t43.5-106.5Q330-420 393-420q28 0 50.5 8t39.5 22v-420q0-13 8.5-21.5T513-840h174q13 0 21.5 8.5T717-810v75q0 13-8.5 21.5T687-705H543v435q0 63-43.5 106.5T393-120q-63 0-106.5-43.5Z",
    lock: "M220-80q-24.75 0-42.37-17.63Q160-115.25 160-140v-434q0-24.75 17.63-42.38Q195.25-634 220-634h70v-96q0-78.85 55.61-134.42Q401.21-920 480.11-920q78.89 0 134.39 55.58Q670-808.85 670-730v96h70q24.75 0 42.38 17.62Q800-598.75 800-574v434q0 24.75-17.62 42.37Q764.75-80 740-80H220Zm0-60h520v-434H220v434Zm314.5-162.03Q557-324.06 557-355q0-30-22.67-54.5t-54.5-24.5q-31.83 0-54.33 24.5t-22.5 55q0 30.5 22.67 52.5t54.5 22q31.83 0 54.33-22.03ZM350-634h260v-96q0-54.17-37.88-92.08-37.88-37.92-92-37.92T388-822.08q-38 37.91-38 92.08v96ZM220-140v-434 434Z",
    fan: "M424-80q-51 0-77.5-30.5T320-180q0-26 11.5-50.5T367-271q22-14 36.5-37.5T425-373q-1 0-1-.5t-2-1.5l-116 41q-17 6-33 10t-33 4q-63 0-111.5-55T80-536q0-51 30.5-77.5T179-640q26 0 51 11.5t41 35.5q14 22 39.5 37.5T373-535q.67-1 1.33-2 .67-1 .67-2l-41-115q-6-17-10-33t-4-32q0-64 55-112.5T536-880q51 0 77.5 30.5T640-781q0 26-11.5 51T593-689q-26 17-40.5 45T536-586q1 1 1.5.5t1.5 1.5l115-43q17-6 32.5-9.5T719-640q81 0 121 67t40 149q0 51-32 77.5T777-320q-25 0-48.5-11.5T689-367q-14-22-37.5-36.5T587-426q-1 2-1.6 3.06-.6 1.06-1.4 1.94l42 115q6 16 10 30.5t4 30.5q1 65-54 115T424-80Zm56-340q25 0 42.5-17.5T540-480q0-25-17.5-42.5T480-540q-25 0-42.5 17.5T420-480q0 25 17.5 42.5T480-420Zm-58-165q12-5 26-9t28-6q8-45 29.5-81t54.5-58q10-7 15-17.5t5-24.5q0-16.42-10.5-27.71T536-820q-43 0-98.5 20.55-55.5 20.54-57.5 80.32 0 11.21 2.5 21.17T388-680l34 95ZM240-380q14 0 40-8l95-34q-8-14-11.5-28t-3.5-26q-45-8-81-29.5T221-560q-7-10-19-15t-23-5q-19 0-29 10.5T140-536q0 61.94 25.63 108.97Q191.25-380 240-380Zm184 240q53.13 0 104.57-23Q580-186 580-242q0-11-2-19t-6-19l-34-95q-13 6-26.5 10t-27.5 5q-8 45-29.5 81T400-221q-9 6-14.5 18.5T380-179q1 15 11 27t33 12Zm353-240q16.83 0 29.91-9.17Q820-398.33 820-424q0-44-20.5-99t-81.33-57q-11.17 0-20.67 2-9.5 2-17.5 5l-95 35q5 8 10 25.5t5 28.5q45 8 81 29.5t58 54.5q6 8 16.67 14 10.66 6 21.33 6ZM600-484ZM476-600ZM360-476Zm124 116Z",
    smoke: "M485-77q-12-4-17.5-15t-1.5-23q10-30 8.5-57.5T456-228q-28-45-30.5-83t12.5-87q4-11 14.5-17t22.5-2q12 4 17.5 15t1.5 23q-11 32-10 58t20 55q27 44 30 83t-12 87q-4 11-14.5 17T485-77Zm-176 0q-12-4-17.5-15t-1.5-23q10-29 8.5-58T280-229q-29-42-30.5-82t12.5-87q4-11 14.5-17t22.5-2q12 4 17.5 15t1.5 23q-10 30-10 58.5t20 55.5q27 41 29.5 82.5T346-96q-4 11-14.5 17T309-77Zm348 0q-12-4-17.5-15t-1.5-23q10-29 8.5-58T628-229q-29-41-30.5-82t12.5-87q4-11 14.5-17t22.5-2q12 4 17.5 15t1.5 23q-11 31-10.5 57.5T676-266q28 42 30 82.5T694-96q-4 11-14.5 17T657-77ZM180-780v60h600v-60H180Zm121 120 18 60h322l18-60H301Zm18 120q-20 0-35.5-11.5T262-582l-25-78h-57q-25 0-42.5-17.5T120-720v-60q0-25 17.5-42.5T180-840h600q25 0 42.5 17.5T840-780v60q0 25-17.5 42.5T780-660h-57l-30 81q-7 17-22.5 28T636-540H319ZM180-780v60-60Z",
    water: "M251.5-174Q160-268 160-408q0-64 29-127t72.5-121q43.5-58 94-108.5T450-854q7-6 14.5-8.5T480-865q8 0 15.5 2.5T510-854q44 39 94.5 89.5t94 108.5Q742-598 771-535t29 127q0 140-91.5 234T480-80q-137 0-228.5-94ZM666-216.5Q740-293 740-408q0-79-66.5-179.5T480-800Q353-688 286.5-587.5T220-408q0 115 74 191.5T480-140q112 0 186-76.5ZM480-480Zm-1 272q16 0 24.5-5.5T512-230q0-11-8.5-17t-25.5-6q-42 0-85.5-26.5T337-373q-2-9-9-14.5t-15-5.5q-11 0-17 8.5t-4 17.5q15 84 71 121.5T479-208Z",
    inputs: "M300-40q-24.75 0-42.37-17.63Q240-75.25 240-100v-760q0-24.75 17.63-42.38Q275.25-920 300-920h360q24.75 0 42.38 17.62Q720-884.75 720-860v760q0 24.75-17.62 42.37Q684.75-40 660-40H300Zm0-60h360v-760H300v760Zm258-502.12q32-32.12 32-78T557.88-758q-32.12-32-78-32T402-757.88q-32 32.12-32 78T402.12-602q32.12 32 78 32T558-602.12Zm-113.5-42.2q-14.5-14.33-14.5-35.5 0-21.18 14.32-35.68 14.33-14.5 35.5-14.5 21.18 0 35.68 14.32 14.5 14.33 14.5 35.5 0 21.18-14.32 35.68-14.33 14.5-35.5 14.5-21.18 0-35.68-14.32Zm-23 225.64q8.5-8.67 8.5-21.5 0-12.82-8.68-21.32-8.67-8.5-21.5-8.5-12.82 0-21.32 8.68-8.5 8.67-8.5 21.5 0 12.82 8.68 21.32 8.67 8.5 21.5 8.5 12.82 0 21.32-8.68Zm160 0q8.5-8.67 8.5-21.5 0-12.82-8.68-21.32-8.67-8.5-21.5-8.5-12.82 0-21.32 8.68-8.5 8.67-8.5 21.5 0 12.82 8.68 21.32 8.67 8.5 21.5 8.5 12.82 0 21.32-8.68Zm-160 120q8.5-8.67 8.5-21.5 0-12.82-8.68-21.32-8.67-8.5-21.5-8.5-12.82 0-21.32 8.68-8.5 8.67-8.5 21.5 0 12.82 8.68 21.32 8.67 8.5 21.5 8.5 12.82 0 21.32-8.68Zm160 0q8.5-8.67 8.5-21.5 0-12.82-8.68-21.32-8.67-8.5-21.5-8.5-12.82 0-21.32 8.68-8.5 8.67-8.5 21.5 0 12.82 8.68 21.32 8.67 8.5 21.5 8.5 12.82 0 21.32-8.68Zm-160 120q8.5-8.67 8.5-21.5 0-12.82-8.68-21.32-8.67-8.5-21.5-8.5-12.82 0-21.32 8.68-8.5 8.67-8.5 21.5 0 12.82 8.68 21.32 8.67 8.5 21.5 8.5 12.82 0 21.32-8.68Zm160 0q8.5-8.67 8.5-21.5 0-12.82-8.68-21.32-8.67-8.5-21.5-8.5-12.82 0-21.32 8.68-8.5 8.67-8.5 21.5 0 12.82 8.68 21.32 8.67 8.5 21.5 8.5 12.82 0 21.32-8.68ZM300-100v-760 760Z",
    vacuum: "M73-113q-33-33-33-81t33-81q33-33 81-33t81 33q33 33 33 81t-33 81q-33 33-81 33t-81-33Zm120-42q15-15 15-39t-15-39q-15-15-39-15t-39 15q-15 15-15 39t15 39q15 15 39 15t39-15Zm301-285v300q0 24.75-17.62 42.37Q458.75-80 434-80h-98q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h98v-300q0-37.54-26.73-64.27Q380.54-531 343-531H142v133q0 13-8.68 21-8.67 8-21.5 8-12.82 0-21.32-8.63Q82-386.25 82-399v-132q0-24.75 17.63-42.38Q117.25-591 142-591h65v-153q0-72 52-124t124-52q56 0 100 29t65 80l278 671h64q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32Q902.75-80 890-80H684q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h80L489-786q-15-35-41.5-54.5T383-860q-48 0-82 34t-34 82v153h76.16Q406-591 450-547t44 107ZM288-336Z",
    car: "M200-204v44q0 16.67-11.74 28.33Q176.53-120 159.76-120q-16.76 0-28.26-11.67Q120-143.33 120-160v-304q0-4.67.5-9.33.5-4.67 2.5-9.67l78-236q6-19 21.75-30T258-760h444q19.5 0 35.25 11T759-719l78 236q2 5 2.5 9.67.5 4.66.5 9.33v304q0 16.67-11.74 28.33Q816.53-120 799.76-120q-16.76 0-28.26-11.67Q760-143.33 760-160v-44H200Zm3-330h554l-55-166H258l-55 166Zm-23 60v210-210Zm105.76 160q23.24 0 38.74-15.75Q340-345.5 340-368q0-23.33-15.75-39.67Q308.5-424 286-424q-23.33 0-39.67 16.26Q230-391.47 230-368.24q0 23.24 16.26 38.74 16.27 15.5 39.5 15.5ZM675-314q23.33 0 39.67-15.75Q731-345.5 731-368q0-23.33-16.26-39.67Q698.47-424 675.24-424q-23.24 0-38.74 16.26-15.5 16.27-15.5 39.5 0 23.24 15.75 38.74Q652.5-314 675-314Zm-495 50h600v-210H180v210Z",
    wallbox: "M220-552h269v-228H220v228Zm0 372h269v-312H220v312Zm269 0H220h269Zm30 60H190q-12.75 0-21.37-8.63Q160-137.25 160-150v-630q0-24 18-42t42-18h269q24 0 42 18t18 42v288h65q20.71 0 35.36 14.64Q664-462.71 664-442v219q0 22 17.5 36.5T722-172q23 0 43-14.5t20-36.5v-387h-15q-12.75 0-21.37-8.63Q740-627.25 740-640v-75q0-6 4.5-10.5T755-730h5v-35q0-6 4.5-10.5T775-780q6 0 10.5 4.5T790-765v35h40v-35q0-6 4.5-10.5T845-780q6 0 10.5 4.5T860-765v35h5q6 0 10.5 4.5T880-715v75q0 12.75-8.62 21.37Q862.75-610 850-610h-15v386.69Q835-180 801-150t-79.18 30q-44.16 0-75.99-30T614-223v-219h-65v292q0 12.75-8.62 21.37Q531.75-120 519-120Zm-182-94 88-140h-53v-105l-87 140h52v105Z",
    heatpump: "M310-310q-70-70-70-170t70-170q70-70 170-70t170 70q70 70 70 170t-70 170q-70 70-170 70t-170-70Zm150 9v-131l-92 92q20 17 43 27t49 12Zm40 0q26-3 49-13.5t43-25.5l-92-92v131Zm120-67q16-20 27-43t13-49H528l92 92Zm-92-132h131q-2-26-12-49t-27-43l-92 92Zm-28-28 92-92q-20-16-43-26.5T500-659v131Zm1.5 69.32q8.5-8.67 8.5-21.5 0-12.82-8.68-21.32-8.67-8.5-21.5-8.5-12.82 0-21.32 8.68-8.5 8.67-8.5 21.5 0 12.82 8.68 21.32 8.67 8.5 21.5 8.5 12.82 0 21.32-8.68ZM460-528v-131q-26 1-49 11.5T368-620l92 92Zm-159 28h131l-92-92q-16 20-26.5 43T301-500Zm39 132 92-92H301q3 26 13 49t26 43ZM180-120q-24 0-42-18t-18-42v-600q0-24 18-42t42-18h600q24 0 42 18t18 42v600q0 24-18 42t-42 18H180Zm0-60h600v-600H180v600Zm0-600v600-600Z",
    irrigation: "M451-490q-12-12-12-29t12-29q12-12 29-12t29 12q12 12 12 29t-12 29q-12 12-29 12t-29-12Zm0-160q-12-12-12-29t12-29q12-12 29-12t29 12q12 12 12 29t-12 29q-12 12-29 12t-29-12Zm0-160q-12-12-12-29t12-29q12-12 29-12t29 12q12 12 12 29t-12 29q-12 12-29 12t-29-12Zm119 399q-12-12-12-29t12-29q12-12 29-12t29 12q12 12 12 29t-12 29q-12 12-29 12t-29-12Zm113-114q-12-12-12-29t12-29q12-12 29-12t29 12q12 12 12 29t-12 29q-12 12-29 12t-29-12Zm113-112q-12-12-12-29t12-29q12-12 29-12t29 12q12 12 12 29t-12 29q-12 12-29 12t-29-12ZM332-411q-12-12-12-29t12-29q12-12 29-12t29 12q12 12 12 29t-12 29q-12 12-29 12t-29-12ZM219-525q-12-12-12-29t12-29q12-12 29-12t29 12q12 12 12 29t-12 29q-12 12-29 12t-29-12ZM106-637q-12-12-12-29t12-29q12-12 29-12t29 12q12 12 12 29t-12 29q-12 12-29 12t-29-12Zm344 387H320q-13 0-21.5-8.5T290-280q0-13 8.5-21.5T320-310h320q13 0 21.5 8.5T670-280q0 13-8.5 21.5T640-250H510v140q0 13-8.5 21.5T480-80q-13 0-21.5-8.5T450-110v-140Z",
    other: "M411-635ZM140-160q-24 0-42-18t-18-42v-520q0-24 18-42t42-18h710q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H140v520h107q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H140Zm680-60v-400H621v400h199Zm-214 60q-18 0-31.5-13.5T561-205v-430q0-18 13.5-31.5T606-680h229q18 0 31.5 13.5T880-635v430q0 18-13.5 31.5T835-160H606Zm115-360q12 0 21-9t9-21q0-12-9-21t-21.48-9Q709-580 700-571t-9 21.48q0 11.52 9 20.52t21 9ZM352-182l-12-44q-18-15-28.5-36.74Q301-284.48 301-310t10.5-47.26Q322-379 340-394l12-44q3.17-9.86 11.08-15.93Q371-460 381-460h60q10 0 17.92 6.07 7.91 6.07 11.08 15.93l12 44q18 15 28.5 36.74Q521-335.52 521-310t-10.5 47.26Q500-241 482-226l-12 44q-3.17 9.86-11.08 15.93Q451-160 441-160h-60q-10 0-17.92-6.07-7.91-6.07-11.08-15.93Zm59.47-58q30.53 0 50.03-20.38t19.5-49.5q0-29.12-21-49.62-21-20.5-49-20.5t-49 19.77q-21 19.76-21 50Q341-280 360.97-260q19.96 20 50.5 20ZM721-420Z",
    identify: "M330-140v-383l-80-117q-5.38-7.73-7.69-16.23Q240-664.73 240-674v-146q0-24.75 17.63-42.38Q275.25-880 300-880h360q24.75 0 42.38 17.62Q720-844.75 720-820v146q0 9.27-2.31 17.77T710-640l-80 117v383q0 24.75-17.62 42.37Q594.75-80 570-80H390q-24.75 0-42.37-17.63Q330-115.25 330-140Zm114-200.82q-15-14.83-15-36Q429-398 443.82-413q14.83-15 36-15Q501-428 516-413.18q15 14.83 15 36Q531-356 516.18-341q-14.83 15-36 15Q459-326 444-340.82ZM300-764h360v-56H300v56Zm360 60H300v35l90 131v398h180v-398l90-131v-35ZM480-480Z",
    close: "M480-438 270-228q-9 9-21 9t-21-9q-9-9-9-21t9-21l210-210-210-210q-9-9-9-21t9-21q9-9 21-9t21 9l210 210 210-210q9-9 21-9t21 9q9 9 9 21t-9 21L522-480l210 210q9 9 9 21t-9 21q-9 9-21 9t-21-9L480-438Z",
    check: "m378-332 363-363q9-9 21.5-9t21.5 9q9 9 9 21.5t-9 21.5L399-267q-9 9-21 9t-21-9L175-449q-9-9-8.5-21.5T176-492q9-9 21.5-9t21.5 9l159 160Z",
    undo: "M289-200q-13 0-21.5-8.5T259-230q0-13 8.5-21.5T289-260h280q70 0 120.5-46.5T740-422q0-69-50.5-115.5T569-584H274l93 93q9 9 9 21t-9 21q-9 9-21 9t-21-9L181-593q-5-5-7-10t-2-11q0-6 2-11t7-10l144-144q9-9 21-9t21 9q9 9 9 21t-9 21l-93 93h294q95 0 163.5 64T800-422q0 94-68.5 158T568-200H289Z",
    remove: "M230-450q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h500q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H230Z",
    add: "M450-450H230q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h220v-220q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v220h220q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H510v220q0 12.75-8.68 21.37-8.67 8.63-21.5 8.63-12.82 0-21.32-8.63-8.5-8.62-8.5-21.37v-220Z"
  };
  ICONS.dimmer = ICONS.light;
  var KINDS = { light: "light", dimmer: "light", switch: "power", outlet: "power", fan: "climate", thermostat: "climate", temperature: "climate",
    humidity: "climate", heatpump: "climate", blind: "blind", contact: "sensor", motion: "sensor", smoke: "sensor", water: "sensor", lock: "sensor",
    inputs: "sensor", media: "media" };
  var KIND_ORDER = ["light", "power", "climate", "blind", "sensor", "media", "other"];
  // questions "Is this a room?" shown at once
  var MAX_QUESTIONS = 3;
  var TOAST_TIME = 8000;
  // values older than this are read again when the page is used
  var VALUES_AGE = 20000;

  var api = fhempyPageApi(device);
  var root = $("#fhempyRooms");
  var data = null;
  // view: "open", "all", "none" or "room" (then room is its name)
  var S = { view: "open", room: "", kind: "", find: "", picked: {}, last: "", wrong: {}, edit: "", typed: "", questions: false, groups: false };
  // changes: one is sent, the others wait. undo: changes which can be taken back
  var queue = [], sending = false, fresh = null, undo = [], errors = [], toastTimer = null;
  // current values of the devices: {id: {temperature: 8.2, ...}}
  var values = {}, valuesTime = 0, valuesAsked = false;

  function t(key, values, group) {
    var text = (group ? TEXTS[group] : TEXTS)[key];
    if (!text) return key;
    text = text[api.lang === "DE" ? 0 : 1];
    return text.replace(/\{(\w)\}/g, function (m, k) { return values && values[k] !== undefined ? values[k] : m; });
  }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html().replaceAll('"', "&quot;"); }
  function lower(v) { return String(v || "").toLowerCase(); }
  function plain(v) { return lower(v).replace(/[\s_.-]/g, ""); }
  function clone(v) { return JSON.parse(JSON.stringify(v)); }
  function byName(a, b) { return lower(a.name) < lower(b.name) ? -1 : 1; }
  function count(n) { return n === 1 ? t("device") : t("devices", { n: n }); }
  function ids(list) { return list.map(function (d) { return d.id; }); }

  // --- data ------------------------------------------------------------------

  // every device once, inRooms: the rooms it is in
  function allDevices() {
    var seen = {}, list = [];
    data.rooms.forEach(function (r) {
      r.devices.forEach(function (d) {
        if (!seen[d.id]) { seen[d.id] = $.extend({}, d, { inRooms: [] }); list.push(seen[d.id]); }
        seen[d.id].inRooms.push(r.name);
      });
    });
    return list.concat(data.unassigned, data.no_room);
  }
  function roomOf(name) { return data.rooms.filter(function (r) { return r.name === name; })[0]; }
  function pickedIds() { return Object.keys(S.picked); }
  function named(list) {
    if (list.length !== 1) return count(list.length);
    var found = allDevices().filter(function (d) { return d.id === list[0]; })[0];
    return found ? found.name : list[0];
  }

  // the same change in the data of the page, before FHEM has it
  function change(op) {
    if (op.op === "move" || op.op === "needs_room") {
      var moved = [];
      allDevices().forEach(function (d) {
        if (op.devices.indexOf(d.id) >= 0) { d = $.extend({}, d); delete d.inRooms; delete d.suggestion; moved.push(d); }
      });
      var stays = function (d) { return op.devices.indexOf(d.id) < 0; };
      data.rooms.forEach(function (r) { r.devices = r.devices.filter(stays); });
      data.unassigned = data.unassigned.filter(stays);
      data.no_room = data.no_room.filter(stays);
      var target = data.unassigned;
      if (op.op === "needs_room" && !op.needed) target = data.no_room;
      if (op.room) {
        if (!roomOf(op.room)) addRoom(op.room);
        target = roomOf(op.room).devices;
      }
      moved.forEach(function (d) { target.push(d); });
      target.sort(byName);
    } else if (op.op === "group") {
      var target = data.technical.filter(function (g) { return g.name === op.room; })[0];
      if (!target && op.member) {
        target = { name: op.room, sure: true, reason: "user", count: 0, examples: [] };
        data.technical.push(target);
        data.technical.sort(byName);
      }
      allDevices().forEach(function (d) {
        if (op.devices.indexOf(d.id) < 0 || !d.groups || (d.groups.indexOf(op.room) >= 0) === op.member) return;
        d.groups = op.member ? d.groups.concat(op.room) : d.groups.filter(function (g) { return g !== op.room; });
        target.count += op.member ? 1 : -1;
      });
    } else if (op.op === "kind") {
      var room = roomOf(op.room), group = data.technical.filter(function (g) { return g.name === op.room; })[0];
      if (op.kind === "real") {
        if (room) { room.sure = true; room.reason = "user"; } else addRoom(op.room);
        data.technical = data.technical.filter(function (g) { return g !== group; });
      } else {
        data.rooms = data.rooms.filter(function (r) { return r !== room; });
        if (group) { group.sure = true; group.reason = "user"; }
        else if (room && op.kind === "technical") data.technical.push({ name: op.room, sure: true, reason: "user", count: room.devices.length, examples: [] });
      }
    } else if (op.op === "rename") {
      var source = roomOf(op.from), into = roomOf(op.to);
      if (!source) return;
      if (into) {
        into.devices = into.devices.concat(source.devices).sort(byName);
        data.rooms = data.rooms.filter(function (r) { return r !== source; });
      } else { source.name = op.to; data.rooms.sort(byName); }
    }
  }
  function addRoom(name) {
    data.rooms.push({ name: name, sure: true, reason: "user", devices: [] });
    data.rooms.sort(byName);
  }

  // keep: sets the selection which stays after the change
  function run(ops, text, keep) {
    if (!ops.length) return;
    var entry = { ops: ops, before: clone(data) };
    ops.forEach(change);
    queue.push(entry);
    undo.push(entry);
    if (undo.length > 20) undo.shift();
    finish(text, false, keep);
  }
  function takeBack() {
    var last = undo.pop();
    if (!last) return;
    data = clone(last.before);
    // not sent yet: FHEM never hears of it
    if (queue.indexOf(last) >= 0 && !last.rid) queue.splice(queue.indexOf(last), 1);
    else queue.push({ undo: last });
    finish(t("undone"), true);
  }
  function finish(text, noUndo, keep) {
    S.picked = {}; S.typed = ""; S.edit = ""; errors = []; fresh = null;
    if (keep) keep();
    if (S.view === "room" && !roomOf(S.room)) S.view = "open";
    render();
    toast(text, noUndo);
    send();
    loadValues();
  }
  function send() {
    if (sending || !queue.length) return;
    var entry = queue[0];
    var payload = { ops: entry.undo ? [{ op: "undo", rid: entry.undo.rid }] : entry.ops };
    sending = true;
    api.apply(payload, function (answer) {
      sending = false;
      queue.shift();
      if (answer.error || !answer.rooms) {
        // unknown what FHEM has now: read it again
        queue = []; undo = [];
        errors = [answer.error || t("failed")];
        api.call("get " + device + " overview", receive);
        return;
      }
      if ((answer.errors || []).length) errors = answer.errors;
      receive(answer);
      send();
    });
    // the name of this change for undo
    entry.rid = payload.rid;
  }

  function receive(answer) {
    if (answer.lang) api.lang = answer.lang;
    if (answer.error || !answer.rooms || !answer.no_room) {
      root.html('<div class="ho-err">' + esc(answer.error || t(answer.rooms ? "old" : "failed")) + "</div>");
      return;
    }
    // the user is choosing: nothing moves under the finger
    if (data && (pickedIds().length || S.edit)) { fresh = answer; head(); return; }
    fresh = null;
    data = answer;
    queue.forEach(function (entry) {
      if (entry.undo) data = clone(entry.undo.before);
      else { entry.before = clone(data); entry.ops.forEach(change); }
    });
    known = {};
    allDevices().forEach(function (d) { known[d.id] = true; });
    if (S.view === "room" && !roomOf(S.room)) S.view = "open";
    render();
  }

  // --- values and identify ---------------------------------------------------

  function loadValues(now) {
    if (valuesAsked || document.hidden || (!now && Date.now() - valuesTime < VALUES_AGE)) return;
    valuesAsked = true;
    api.call("get " + device + " values", function (answer) {
      valuesAsked = false;
      valuesTime = Date.now();
      if (!answer.values) return;
      values = answer.values;
      valuesChanged();
    });
  }
  function valuesChanged(ids) {
    root.find(".ho-dev[data-dev]").each(function () {
      var id = $(this).attr("data-dev");
      if (ids && ids.indexOf(id) < 0) return;
      $(this).removeClass("on warn").addClass(stateClass(id)).find(".ho-val").text(valueText(id));
    });
    if (shownInfo) shownInfo.head();
  }
  // the colour of the symbol, as in the rooms of Fresh UI
  function stateClass(id) {
    var all = values[id] || {};
    return all.on || all.playing ? "on" : all.closed === false || all.alarm === true ? "warn" : "";
  }

  // --- changes of the devices, as soon as FHEM reports them ------------------
  // Somebody switches a lamp or opens a window to see which device it is.
  var known = {}, changedIds = {}, changesAsked = false, seen = {};
  // a change of these is something somebody did, not a measured value
  var ACTIONS_SEEN = ["on", "level", "closed", "tilted", "occupied", "position", "alarm", "locked", "playing"];

  function listen() {
    if (freshUi()) window.freshUiLive(device);
    else {
      document.body.setAttribute("longpollfilter", ".*");
      if (window.FW_pollConn) {
        // FHEMWEB would report the end of the old connection as an error
        FW_pollConn.onclose = FW_pollConn.onerror = FW_pollConn.onmessage = FW_pollConn.onreadystatechange = null;
        FW_longpoll();
      }
    }
    FW_widgets.fhempyRooms = { updateDevs: function (lines) { if (document.contains(root[0])) heard(lines); } };
  }
  // lines of FHEMWEB: [device or device-reading, value, html]
  function heard(lines) {
    lines.forEach(function (line) {
      var key = String(line[0]), id = key.split("-")[0];
      if (!known[id] || /-ts$/.test(key) || seen[key] === line[1]) return;
      seen[key] = line[1];
      changedIds[id] = true;
      if (shownInfo && shownInfo.id === id) shownInfo.heard(key.slice(id.length + 1), String(line[1]));
    });
    askChanged();
  }
  function askChanged() {
    var ids = Object.keys(changedIds);
    if (changesAsked || document.hidden || !ids.length) return;
    changesAsked = true;
    // a scene switches many at once
    ids = ids.slice(0, 40);
    ids.forEach(function (id) { delete changedIds[id]; });
    api.call("get " + device + " values " + ids.join(","), function (answer) {
      // sensors report all the time, FHEM is asked at most twice a second
      setTimeout(function () { changesAsked = false; askChanged(); }, 500);
      if (!answer.values) return;
      var acted = ids.filter(function (id) {
        var old = values[id], now = answer.values[id];
        if (now) values[id] = now; else delete values[id];
        return old && now && ACTIONS_SEEN.some(function (k) { return old[k] !== undefined && old[k] !== now[k]; });
      });
      valuesChanged(ids);
      acted.forEach(function (id) {
        var box = $(tileOf(id)).removeClass("acted");
        if (!box.length) return;
        void box[0].offsetWidth; // starts the animation again
        box.addClass("acted");
        setTimeout(function () { box.removeClass("acted"); }, 4000);
      });
    });
  }
  function num(v, unit) {
    var text = String(Math.round(v * 10) / 10);
    return (api.lang === "DE" ? text.replace(".", ",") : text) + "\u00a0" + unit;
  }
  function word(key) { return t(key, null, "values"); }
  // [part of the values, its text]
  var VALUE_TEXTS = [
    ["unreachable", function () { return word("unreachable"); }],
    ["temperature", function (v) { return num(v, "°C"); }],
    ["current", function (v) { return num(v, "°C"); }],
    ["target", function (v) { return word("target") + " " + num(v, "°C"); }],
    ["humidity", function (v) { return num(v, "%"); }],
    ["co2", function (v) { return num(v, "ppm"); }],
    ["on", function (v, all) { return all.playing ? "" : word(v ? "on" : "off"); }],
    ["level", function (v, all) { return all.on === false ? "" : num(v, "%"); }],
    ["percent", function (v, all) { return all.on === false ? "" : num(v, "%"); }],
    ["power", function (v) { return num(v, "W"); }],
    ["closed", function (v, all) { return word(v ? "closed" : all.tilted ? "tilted" : "open"); }],
    ["occupied", function (v) { return word(v ? "occupied" : "quiet"); }],
    ["position", function (v) { return v === 0 ? word("closed") : v === 100 ? word("open") : num(v, "%") + " " + word("openAt"); }],
    ["alarm", function (v) { return word(v ? "alarm" : "ok"); }],
    ["locked", function (v) { return word(v ? "locked" : "unlocked"); }],
    ["playing", function (v) { return v ? word("playing") : ""; }],
    ["title", function (v, all) { return all.playing ? v : ""; }],
    ["text", function (v) { return v; }]
  ];
  function valueText(id) {
    var all = values[id];
    if (!all) return "";
    return VALUE_TEXTS.map(function (e) { return all[e[0]] === undefined ? "" : e[1](all[e[0]], all); }).filter(Boolean).slice(0, 3).join(" · ");
  }
  function identify(id) {
    clearTimeout(toastTimer);
    root.find(".ho-toasts").empty();
    var tileBox = $(tileOf(id)).addClass("show");
    setTimeout(function () { tileBox.removeClass("show"); loadValues(true); }, 6000);
    api.apply({ identify: id }, function (answer) {
      if (answer.error) { tileBox.removeClass("show"); toast(answer.error, true); }
      else toast(t("showing", { d: named([id]) }), true);
    });
  }

  // --- readings and attributes of a device (press and hold) ------------------

  var shownInfo = null;
  // in Fresh UI the back button closes it too
  function layer(inner, onClose) {
    if (freshUi() && window.freshUiLayer) return window.freshUiLayer(inner, onClose);
    var box = $('<div class="ho-layer">').html(inner).appendTo("body");
    var close = function () { box.remove(); document.removeEventListener("keydown", key, true); onClose(); };
    var key = function (e) { if (e.key === "Escape") { e.preventDefault(); e.stopImmediatePropagation(); close(); } };
    document.addEventListener("keydown", key, true);
    box.on("mousedown", function (e) { if (e.target === box[0]) close(); });
    return { el: box[0], close: close };
  }
  // today only the time
  function when(time) {
    var d = new Date(), two = function (n) { return String(n).padStart(2, "0"); };
    var today = d.getFullYear() + "-" + two(d.getMonth() + 1) + "-" + two(d.getDate());
    time = String(time || "");
    return time.indexOf(today) === 0 ? time.slice(11) : time.slice(0, 16);
  }
  function info(id) {
    var d = allDevices().filter(function (x) { return x.id === id; })[0];
    if (!d || shownInfo) return;
    var o = layer('<div class="ho-pop" role="dialog" aria-modal="true" aria-label="' + esc(d.name) + '"><header></header><div class="ho-pb"><p>' + esc(t("loading")) + "</p></div><footer>" +
      button("choose", esc(t(S.picked[id] ? "deselect" : "choose"))) + (d.identify ? button("identify", icon("identify") + esc(t("identify")), "ho-b", attr("id", id) + attr("how", d.identify)) : "") +
      '<a class="ho-b" href="' + esc(FW_root + "?detail=" + encodeURIComponent(id)) + '">' + esc(t("devicePage")) + "</a></footer></div>", function () { shownInfo = null; });
    var pop = $(o.el).find(".ho-pop"), mine = { id: id };
    mine.head = function () {
      pop.removeClass("on warn").addClass(stateClass(id)).find("header").html('<span class="ho-ic"><span class="ho-own">' + devIcon(id, d.kind) + '</span></span><span class="ho-tx"><b>' + esc(d.name) + "</b><i>" +
        '<span class="ho-val">' + esc(valueText(id)) + "</span>" + esc(id + " · " + d.type) + "</i></span>" + button("close", icon("close"), "ho-x", ' aria-label="' + esc(t("cancel")) + '"'));
    };
    mine.heard = function (reading, value) {
      var row = pop.find("tr").filter(function () { return $(this).attr("data-reading") === reading; });
      if (!row.length) return;
      row.find("td").eq(1).text(value);
      row.find("td").eq(2).text(new Date().toTimeString().slice(0, 8));
      row.removeClass("new");
      void row[0].offsetWidth; // starts the animation again
      row.addClass("new");
    };
    shownInfo = mine;
    mine.head();
    pop.on("click", "button[data-act]", function () {
      var act = $(this).attr("data-act");
      if (act !== "close" && act !== "choose") { o.close(); ACTIONS[act]($(this)); return; }
      o.close();
      if (act === "choose") pick(id);
    });
    pop.on("click", "a", function (e) {
      // the layer has its own entry in the history, it goes first
      if (e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault(); e.stopPropagation();
      var to = this.href;
      o.close();
      setTimeout(function () { location.href = to; }, 50);
    });
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent("jsonlist2 " + id) + "&XHR=1", function (text) {
      var found = null;
      try { found = JSON.parse(text).Results[0]; } catch (e) { /* shown below */ }
      if (!document.contains(pop[0])) return;
      pop.find(".ho-pb").html(!found ? "<p>" + esc(t("noInfo")) + "</p>" : table("readings", found.Readings, function (r) { return [r.Value, when(r.Time)]; }) +
        table("attributes", found.Attributes, function (v) { return [v]; }));
    });
  }
  function table(title, all, cells) {
    var names = Object.keys(all || {}).sort(function (a, b) { return lower(a) < lower(b) ? -1 : 1; });
    return "<h3>" + esc(t(title)) + " <span>" + names.length + "</span></h3>" + (names.length ? "<table>" + names.map(function (n) {
      var c = cells(all[n]);
      return "<tr" + (title === "readings" ? attr("reading", n) : "") + "><td>" + esc(n) + "</td><td>" + esc(c[0]) + "</td>" + (c.length > 1 ? "<td>" + esc(c[1]) + "</td>" : "") + "</tr>";
    }).join("") + "</table>" : "<p>" + esc(t("noneOf")) + "</p>");
  }

  // --- actions ---------------------------------------------------------------

  function assign(room, list) {
    list = list || pickedIds();
    // devices which are only in this room already stay
    var there = {};
    allDevices().forEach(function (d) { if (d.inRooms && d.inRooms.length === 1 && d.inRooms[0] === room) there[d.id] = true; });
    list = list.filter(function (id) { return !there[id]; });
    if (!list.length) { clearPicked(); return; }
    run([{ op: "move", devices: list, room: room }], room ? t("moved", { d: named(list), r: room }) : t("movedOut", { d: named(list) }));
  }
  // devices which need no room: into a technical group, out of it if all are in it
  function groupMode() { return S.view === "none" && pickedIds().length > 0; }
  function picksIn(group) {
    return data.no_room.filter(function (d) { return S.picked[d.id] && d.groups.indexOf(group) >= 0; }).length;
  }
  function assignGroup(group) {
    if (roomOf(group)) { toast(t("isRoomAlready", { r: group }), true); return; }
    var list = pickedIds(), member = picksIn(group) < list.length;
    var text = t(member ? "grouped" : "ungrouped", { d: named(list), r: group });
    // the devices often get more than one group: they stay selected
    var picked = S.picked, last = S.last;
    run([{ op: "group", devices: list, room: group, member: member }], text, function () { S.picked = picked; S.last = last; });
  }
  function put(name) { if (groupMode()) assignGroup(name); else assign(name); }
  function clearPicked() {
    steady(function () {
      S.picked = {}; S.typed = ""; S.edit = "";
      if (fresh) receive(fresh); else render();
    });
  }
  function open(view, room) {
    S.view = view; S.room = room || ""; S.kind = ""; S.find = ""; S.last = "";
    root.find(".ho-find").val("");
    clearPicked();
    loadValues();
    // the start of the list, when the page is scrolled further down
    var top = root[0].getBoundingClientRect().top;
    if (top < 0) scroller().scrollBy(0, top - 8);
  }
  function suggested() {
    return data.unassigned.filter(function (d) { return d.suggestion && !S.wrong[d.id]; });
  }
  function acceptAll() {
    var rooms = {}, list = suggested();
    list.forEach(function (d) { (rooms[d.suggestion] = rooms[d.suggestion] || []).push(d.id); });
    run(Object.keys(rooms).map(function (r) { return { op: "move", devices: rooms[r], room: r }; }), t("accepted", { d: count(list.length) }));
  }
  function saveName(name) {
    name = String(name || "").trim();
    if (!name) { ACTIONS.cancelName(); return; }
    if (/[,;|"\\]/.test(name) || name.length > 40) { root.find(".ho-name").addClass("bad"); return; }
    if (S.edit === "rename") {
      var from = S.room;
      if (name === from) { ACTIONS.cancelName(); return; }
      S.room = name;
      run([{ op: "rename", from: from, to: name }], t("moved", { d: from, r: name }));
    } else if (groupMode()) {
      assignGroup(name);
    } else if (pickedIds().length) {
      assign(name);
    } else {
      run([{ op: "kind", room: name, kind: "real" }], name);
    }
  }

  // --- page ------------------------------------------------------------------

  function css() {
    $("#fhempyRoomsCss").remove();
    $("head").append('<style id="fhempyRoomsCss">' +
      "#fhempyRooms,.ho-pop{--c-bg:var(--md-low,#F4F5F7);--c-card:var(--surface,#fff);--c-line:var(--md-outline-variant,#DFE2E8);--c-tx:var(--md-on-surface,#1C2128);--c-mu:var(--md-on-surface-variant,#5F6773);" +
      "--c-ac:var(--md-primary,#2F6FB3);--c-onac:var(--md-on-primary,#fff);--c-soft:var(--md-secondary-container,#DCE9F7);--c-onsoft:var(--md-on-secondary-container,#143A61);" +
      "--c-inv:var(--md-on-surface,#1C2128);--c-oninv:var(--md-surface,#fff);" +
      "font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:var(--c-tx);background:var(--c-bg);border-radius:16px;padding:18px;margin:0 0 16px;max-width:1500px;text-align:left;font-size:var(--fs-m,14px);line-height:1.35}" +
      ".fhth-modpage:has(#fhempyRooms){overflow:visible;background:transparent;padding:0;box-shadow:none}html.fhth #fhempyRooms{background:transparent;padding:0;max-width:none}" +
      "#fhempyRooms *{box-sizing:border-box}#fhempyRooms button,#fhempyRooms input{font-family:inherit;font-size:var(--fs-m,14px);color:inherit;margin:0;box-shadow:none;text-shadow:none}" +
      "#fhempyRooms button{cursor:pointer;touch-action:manipulation}#fhempyRooms :focus-visible{outline:2px solid var(--c-ac);outline-offset:1px}" +
      ".ho-h{display:flex;align-items:center;gap:6px 14px;flex-wrap:wrap;min-height:34px}.ho-h h2{margin:0;font-size:var(--fs-xl,22px);font-weight:600;color:var(--c-tx)}.ho-sum{color:var(--c-mu)}#fhempyRooms .ho-h .ho-b,#fhempyRooms .ho-sec .ho-b,#fhempyRooms .ho-kinds .ho-link{margin-left:auto}" +
      ".ho-prog{height:6px;border-radius:3px;background:var(--c-line);margin:8px 0 14px;overflow:hidden}.ho-prog i{display:block;height:100%;background:var(--c-ac);border-radius:3px;transition:width .3s}" +
      ".ho-cols{display:grid;grid-template-columns:minmax(0,1fr) 330px;gap:18px;align-items:start}" +
      "#fhempyRooms .ho-b{height:34px;padding:0 14px;border-radius:17px;border:1px solid var(--c-line);background:var(--c-card);font-weight:600;white-space:nowrap;max-width:100%;overflow:hidden;text-overflow:ellipsis}#fhempyRooms .ho-b:hover{border-color:var(--c-ac)}" +
      "#fhempyRooms .ho-b.p{background:var(--c-ac);border-color:var(--c-ac);color:var(--c-onac)}#fhempyRooms .ho-b:disabled{opacity:.4;cursor:default}" +
      ".ho-tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:10px}" +
      "#fhempyRooms .ho-find{flex:1 1 190px;min-width:0;height:36px;border-radius:18px;border:1px solid var(--c-line);background:var(--c-card);padding:0 14px}" +
      ".ho-tabs{display:flex;gap:2px;background:var(--c-card);border:1px solid var(--c-line);border-radius:18px;padding:2px;max-width:100%;overflow-x:auto}" +
      "#fhempyRooms .ho-tab{height:30px;border:0;border-radius:15px;background:transparent;padding:0 12px;white-space:nowrap;color:var(--c-mu);font-weight:600}#fhempyRooms .ho-tab.on{background:var(--c-soft);color:var(--c-onsoft)}" +
      ".ho-kinds{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px;align-items:center}#fhempyRooms .ho-kind{height:28px;padding:0 10px;border-radius:8px;border:1px solid var(--c-line);background:transparent;color:var(--c-mu);white-space:nowrap}" +
      "#fhempyRooms .ho-kind.on{background:var(--c-soft);border-color:transparent;color:var(--c-onsoft)}#fhempyRooms .ho-link{border:0;background:transparent;color:var(--c-ac);font-weight:600;padding:4px 6px;height:28px}" +
      ".ho-sec{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:16px 0 8px;font-weight:600}.ho-sec:first-child{margin-top:0}.ho-sec span{color:var(--c-mu);font-weight:400}" +
      ".ho-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(225px,1fr));gap:6px}" +
      ".ho-dev{position:relative;display:flex;align-items:center;gap:9px;min-height:46px;padding:5px 10px;border-radius:10px;border:1px solid var(--c-line);background:var(--c-card);cursor:pointer;user-select:none;-webkit-user-select:none;min-width:0}" +
      ".ho-dev:hover{border-color:var(--c-ac)}.ho-dev.sel{background:var(--c-soft);color:var(--c-onsoft);border-color:var(--c-ac);box-shadow:inset 0 0 0 1px var(--c-ac)}" +
      ".ho-i{width:20px;height:20px;flex:0 0 auto;display:inline-block;vertical-align:middle}#fhempyRooms .ho-i,#fhempyRooms .ho-i *{fill:currentColor}.ho-b .ho-i{width:18px;height:18px;margin:-3px 4px 0 0}.ho-ic{flex:0 0 24px;height:24px;border-radius:12px;display:flex;align-items:center;justify-content:center;color:var(--c-mu)}.ho-own{display:flex;color:inherit}.ho-own>svg,.ho-own>img,#fhempyRooms .ho-own .i{width:20px;height:20px;margin:0}.ho-ic>.ho-i{display:none}.ho-dev.on .ho-ic{color:var(--lit,#b26a00)}.ho-dev.warn .ho-ic{color:var(--warn,#b0400c)}.ho-ic{position:relative}.ho-dev.sel .ho-ic>.ho-i{display:block;position:absolute;right:-6px;bottom:-5px;width:16px;height:16px;border-radius:8px;background:var(--c-ac);color:var(--c-onac)}" +
      ".ho-tx{flex:1;min-width:0}.ho-tx b,.ho-tx i{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.ho-tx b{font-weight:600}.ho-tx i{font-style:normal;font-size:var(--fs-s,12px);color:var(--c-mu)}" +
      ".ho-dev.acted{animation:hoActed 4s ease-out}@keyframes hoActed{0%,60%{background:var(--c-soft);border-color:var(--c-ac);box-shadow:0 0 0 2px var(--c-ac)}}" +
      ".ho-val{color:var(--c-tx);font-weight:600}.ho-val:not(:empty)::after{content:' · ';font-weight:400}.ho-dev.show{animation:hoShow .6s ease-in-out infinite alternate}@keyframes hoShow{to{background:var(--c-soft);border-color:var(--c-ac)}}" +
      "#fhempyRooms .ho-x+.ho-x{margin-left:-6px}#fhempyRooms .ho-x{display:inline-flex;align-items:center;justify-content:center;flex:0 0 28px;height:28px;border:0;border-radius:14px;background:transparent;color:var(--c-mu);padding:0}#fhempyRooms .ho-x:hover{background:var(--c-line)}" +
      ".ho-sug{display:grid;grid-template-columns:190px minmax(0,1fr);gap:8px;padding:6px 0;border-top:1px solid var(--c-line);align-items:start}#fhempyRooms .ho-sug>.ho-b{width:100%;height:46px;border-radius:10px;color:var(--c-ac)}#fhempyRooms .ho-sug>.ho-b:hover{background:var(--c-soft);color:var(--c-onsoft)}" +
      ".ho-ask{border-radius:12px;background:var(--c-card);border:1px solid var(--c-line);border-left:4px solid var(--on,#E09A1A);padding:10px 12px;margin-bottom:14px}.ho-ask>b{display:block;margin-bottom:4px}.ho-q{display:flex;align-items:center;gap:8px;padding:4px 0}#fhempyRooms .ho-ask .ho-link{padding-left:0}" +
      ".ho-side{position:sticky;top:12px;background:var(--c-card);border:1px solid var(--c-line);border-radius:16px;padding:12px;max-height:calc(100vh - 24px);overflow-y:auto}.ho-side.sel{border-color:var(--c-ac);box-shadow:0 0 0 3px color-mix(in srgb,var(--c-ac) 20%,transparent)}" +
      ".ho-ghost{display:none}html.fhth .ho-side{top:76px;max-height:calc(100vh - 92px)}" +
      ".ho-st{display:flex;align-items:center;gap:8px;min-height:30px;margin-bottom:8px;font-weight:600}.ho-st span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
      ".ho-rooms{display:grid;grid-template-columns:1fr 1fr;gap:6px}#fhempyRooms .ho-room{display:flex;align-items:center;gap:6px;height:38px;min-width:0;padding:0 10px;border-radius:10px;border:1px solid var(--c-line);background:transparent;text-align:left}" +
      ".ho-room span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600}.ho-room i{font-style:normal;color:var(--c-mu);font-size:var(--fs-s,12px)}" +
      "#fhempyRooms .ho-room:hover,#fhempyRooms .ho-room.over,#fhempyRooms .ho-room.hit{border-color:var(--c-ac);background:var(--c-soft);color:var(--c-onsoft)}#fhempyRooms .ho-room.on{background:var(--c-soft);color:var(--c-onsoft);border-color:transparent}#fhempyRooms .ho-room.dim{opacity:.35}.ho-side.sel .ho-room{border-color:color-mix(in srgb,var(--c-ac) 45%,var(--c-line))}" +
      ".ho-acts{display:grid;gap:6px;margin-top:8px}.ho-acts .ho-b{width:100%}#fhempyRooms .ho-acts .ho-b{border-style:dashed}.ho-key{color:var(--c-mu);font-size:var(--fs-s,12px);margin-top:10px}" +
      ".ho-edit{display:flex;gap:6px;margin-top:8px}#fhempyRooms .ho-name{flex:1;min-width:0;height:34px;border-radius:10px;border:1px solid var(--c-ac);background:var(--c-card);padding:0 10px}#fhempyRooms .ho-name.bad{border-color:#C62828}" +
      ".ho-tech{margin-top:22px;border-top:1px solid var(--c-line);padding-top:12px}.ho-tech summary{cursor:pointer;font-weight:600}.ho-tech summary span{color:var(--c-mu);font-weight:400}.ho-tech p{color:var(--c-mu);max-width:760px;margin:8px 0}" +
      ".ho-tech .ho-dev{cursor:default}.ho-empty{color:var(--c-mu);padding:18px 4px}.ho-err{background:#FDECEC;color:#8A1F1F;border-radius:10px;padding:8px 12px;margin:0 0 10px}" +
      ".ho-toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:40;display:flex;align-items:center;gap:14px;max-width:calc(100vw - 24px);background:var(--c-inv);color:var(--c-oninv);border-radius:12px;padding:10px 16px;box-shadow:0 4px 16px rgba(0,0,0,.3)}.ho-toast span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
      ".ho-toast[role=alertdialog] span{white-space:normal}" +
      "#fhempyRooms .ho-toast button{border:0;background:transparent;color:inherit;font-weight:700;text-decoration:underline;padding:4px}" +
      ".ho-drag{position:absolute;top:-200px;left:0;background:var(--md-primary,#2F6FB3);color:var(--md-on-primary,#fff);border-radius:12px;padding:8px 14px;font:600 14px sans-serif}" +
      ".ho-layer{position:fixed;inset:0;z-index:60;background:rgba(0,0,0,.45);display:flex;align-items:center;justify-content:center;padding:20px}" +
      "body .ho-pop.ho-pop{padding:0;margin:0}body .ho-pop a.ho-b{color:var(--c-tx)}.ho-pop{box-sizing:border-box;width:560px;max-width:100%;max-height:min(720px,calc(100vh - 40px));display:flex;flex-direction:column;background:var(--c-card);color:var(--c-tx);border-radius:20px;box-shadow:0 8px 32px rgba(0,0,0,.35);font:400 var(--fs-m,14px)/1.35 var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);text-align:left;overflow:hidden}" +
      ".ho-pop .ho-i,.ho-pop .ho-i *{fill:currentColor}.ho-pop header{display:flex;align-items:center;gap:12px;padding:14px 16px;border-bottom:1px solid var(--c-line)}.ho-pop header .ho-tx b{font-size:var(--fs-l,16px);white-space:normal}.ho-pop header .ho-tx i{white-space:normal;overflow-wrap:anywhere}.ho-pop.on .ho-ic{color:var(--lit,#b26a00)}.ho-pop.warn .ho-ic{color:var(--warn,#b0400c)}" +
      ".ho-pb{flex:1;min-height:80px;overflow-y:auto;overscroll-behavior:contain;padding:4px 16px 12px}.ho-pop .ho-pb h3{margin:12px 0 4px;font-size:inherit;font-weight:600;color:var(--c-tx)}.ho-pb h3 span{color:var(--c-mu);font-weight:400}.ho-pb p{color:var(--c-mu);margin:8px 0}" +
      ".ho-pop table{width:100%;border-collapse:collapse;table-layout:auto;background:none;border:0;margin:0}.ho-pop tr{background:none}.ho-pop td{padding:6px 10px 6px 0;border:0;border-top:1px solid var(--c-line);vertical-align:top;text-align:left;color:var(--c-tx)}.ho-pop td:first-child{width:34%;color:var(--c-mu);overflow-wrap:anywhere}.ho-pop td:nth-child(2){font-weight:600;overflow-wrap:anywhere;white-space:pre-wrap}.ho-pop td:nth-child(3){white-space:nowrap;padding-right:0;color:var(--c-mu);font-size:var(--fs-s,12px);text-align:right}" +
      ".ho-pop tr.new td{animation:hoNew 2.5s ease-out}@keyframes hoNew{0%,40%{background:var(--c-soft)}}" +
      ".ho-pop footer{display:flex;flex-wrap:wrap;gap:8px;padding:12px 16px calc(12px + env(safe-area-inset-bottom));border-top:1px solid var(--c-line)}.ho-pop .ho-b{display:inline-flex;align-items:center;box-sizing:border-box;height:36px;padding:0 14px;border-radius:18px;border:1px solid var(--c-line);background:transparent;color:var(--c-tx);font:inherit;font-weight:600;text-decoration:none;cursor:pointer}.ho-pop .ho-b .ho-i{margin:0 6px 0 0}.ho-pop .ho-b:hover{border-color:var(--c-ac)}" +
      ".ho-pop .ho-x{display:inline-flex;align-items:center;justify-content:center;flex:0 0 36px;height:36px;border:0;border-radius:18px;background:transparent;color:var(--c-mu);padding:0;cursor:pointer}.ho-dev{-webkit-touch-callout:none}" +
      "@media (max-width:800px){.ho-layer{align-items:flex-end;padding:0}.ho-pop{width:100%;max-height:80vh;border-radius:20px 20px 0 0}#fhempyRooms{border-radius:0;padding:12px}.ho-cols{display:flex;flex-direction:column;align-items:stretch;gap:12px}.ho-grid,.ho-sug{grid-template-columns:minmax(0,1fr)}#fhempyRooms .ho-sug>.ho-b{height:38px}.ho-key{display:none}" +
      // nothing chosen: the rooms are one line above the list. Chosen: a sheet at the bottom
      "html .ho-side,html.fhth .ho-side{order:-1;position:static;max-height:none;border:0;background:transparent;padding:0}.ho-side .ho-rooms,.ho-ghost .ho-rooms{display:flex;overflow-x:auto;padding-bottom:4px}.ho-side .ho-room,.ho-ghost .ho-room{flex:0 0 auto;max-width:200px}.ho-st{margin-bottom:4px}" +
      "html .ho-side.sel,html.fhth .ho-side.sel{position:fixed;top:auto;left:0;right:0;bottom:0;z-index:36;max-height:50vh;background:var(--c-card);border-top:1px solid var(--c-line);border-radius:20px 20px 0 0;padding:12px 12px calc(12px + env(safe-area-inset-bottom));box-shadow:0 -6px 24px rgba(0,0,0,.22)}" +
      ".ho-side.sel .ho-rooms{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));overflow:visible;gap:5px}.ho-side.sel .ho-room{max-width:none}#fhempyRooms .ho-side.sel .ho-room{height:40px;padding:0 8px}.ho-side.sel .ho-room i{display:none}.ho-side.sel .ho-acts{grid-template-columns:1fr 1fr}#fhempyRooms,html.fhth #fhempyRooms{padding-bottom:calc(12px + var(--ho-rest,0px))}#fhempyRooms.picking,html.fhth #fhempyRooms.picking{padding-bottom:52vh}.picking .ho-ghost{display:block;order:-1;opacity:.4}" +
      ".ho-toast{bottom:16px;width:max-content}html.fhth .ho-toast{bottom:calc(62px + env(safe-area-inset-bottom))}}" +
      "</style>");
  }

  // every symbol is in the page once, the tiles only refer to it
  function sprite() {
    return '<svg width="0" height="0" style="position:absolute" aria-hidden="true">' + Object.keys(ICONS).map(function (k) {
      return '<symbol id="hoIcon-' + k + '" viewBox="0 -960 960 960"><path d="' + ICONS[k] + '"/></symbol>';
    }).join("") + "</svg>";
  }
  function icon(name) {
    return '<svg class="ho-i" aria-hidden="true"><use href="#hoIcon-' + (ICONS[name] ? name : "other") + '"/></svg>';
  }

  // --- the symbol of a device, the same as in its room -----------------------
  // Fresh UI: its own symbol of the device (also the user's icons, open or
  // closed doors). Classic styles: the attribute icon drawn by FHEMWEB.
  // Without both the symbol of the kind.
  var drawn = {};

  function freshUi() { return !!window.freshUiDevIcon && document.documentElement.classList.contains("fhth"); }
  function devIcon(id, kind) {
    if (!freshUi()) return drawn[id] || icon(kind);
    // empty until Fresh UI has read the devices, no change of symbols before the eyes
    return window.freshUiDevIcon(id) || (window.freshUiDevIcon(device) ? icon(kind) : "");
  }
  function iconsChanged(ids) {
    var changed = {};
    (ids || []).forEach(function (id) { changed[id] = true; });
    root.find(".ho-dev[data-dev]").each(function () {
      var id = $(this).attr("data-dev");
      if (ids && !changed[id] && !changed[device]) return;
      var box = $(this).find(".ho-own"), now = devIcon(id, box.attr("data-kind"));
      if (box.data("icon") === now) return;
      box.data("icon", now).html(now);
    });
  }
  function loadIcons() {
    if (freshUi()) return;
    var code = "{ my %i;; foreach my $d (devspec2array('icon=.+')) { my $n = AttrVal($d, 'icon', '');; $i{$d} = FW_makeImage($n) if (FW_iconPath((split('@', $n))[0])) } toJSON(\\%i) }";
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent(code) + "&XHR=1", function (text) {
      var found = {};
      try { found = JSON.parse(text); } catch (e) { return; }
      Object.keys(found).forEach(function (id) { if (/^\s*<(svg|img)\b/i.test(found[id])) drawn[id] = found[id]; });
      iconsChanged();
    });
  }

  function frame() {
    root.html(sprite() + '<div class="ho-top"></div><div class="ho-cols"><div class="ho-main"><div class="ho-asks"></div><div class="ho-tools"><input type="search" class="ho-find" autocomplete="off"><div class="ho-tabs"></div></div>' +
      '<div class="ho-list"></div></div><div class="ho-side"></div><div class="ho-ghost" aria-hidden="true" inert></div></div><details class="ho-tech"></details><div class="ho-toasts"></div>');
    root.find(".ho-find").attr("placeholder", t("search")).attr("aria-label", t("search"));
  }
  function button(act, text, cls, attrs) {
    return '<button type="button" class="' + (cls || "ho-b") + '" data-act="' + act + '"' + (attrs || "") + ">" + text + "</button>";
  }
  function attr(name, value) { return " data-" + name + '="' + esc(value) + '"'; }

  function head() {
    var all = allDevices().length - data.no_room.length, done = all - data.unassigned.length;
    root.find(".ho-top").html('<div class="ho-h"><h2>' + esc(t("title")) + '</h2><span class="ho-sum">' + esc(t("progress", { n: done, a: all })) +
      (queue.length ? " · " + esc(t("saving")) : "") + "</span>" +
      button("undo", icon("undo") + esc(t("undo")), "ho-b", undo.length ? "" : " disabled") + "</div>" +
      '<div class="ho-prog"><i style="width:' + (all ? Math.round(done * 100 / all) : 100) + '%"></i></div>' +
      errors.map(function (e) { return '<div class="ho-err">' + esc(e) + "</div>"; }).join(""));
  }

  function tile(d, extra) {
    // the name made from the device name says nothing new
    var info = [plain(d.id) === plain(d.name) ? "" : d.id].concat(d.groups || []);
    if (S.view === "all" && d.inRooms && d.inRooms.length > 1) info = d.inRooms;
    info = info.filter(Boolean).join(" · ") || d.type;
    return '<div class="ho-dev ' + stateClass(d.id) + (S.picked[d.id] ? " sel" : "") + '" role="checkbox" tabindex="0" aria-checked="' + !!S.picked[d.id] + '" draggable="true"' + attr("dev", d.id) +
      ' title="' + esc(d.name + "\n" + d.id + " · " + d.type + ((d.groups || []).length ? "\n" + d.groups.join(", ") : "") + (extra ? "\n→ " + d.suggestion + ": " + t(d.why, null, "why") : "")) + '">' +
      '<span class="ho-ic">' + '<span class="ho-own"' + attr("kind", d.kind) + ">" + devIcon(d.id, d.kind) + "</span>" + icon("check") + '</span><span class="ho-tx"><b>' + esc(d.name) + '</b><i><span class="ho-val">' + esc(valueText(d.id)) + "</span>" + esc(info) + "</i></span>" +
      (d.identify ? button("identify", icon("identify"), "ho-x", attr("id", d.id) + attr("how", d.identify) + ' title="' + esc(t("identify")) + '" aria-label="' + esc(t("identify")) + '"') : "") + (extra || "") + "</div>";
  }
  function grid(list) { return '<div class="ho-grid">' + list.map(function (d) { return tile(d); }).join("") + "</div>"; }
  function section(title, n, right) { return '<div class="ho-sec">' + esc(title) + " <span>" + n + "</span>" + (right || "") + "</div>"; }

  function inView() {
    if (S.view === "open") return data.unassigned;
    if (S.view === "none") return data.no_room;
    if (S.view === "room") return roomOf(S.room).devices;
    return allDevices();
  }
  function matches(d) {
    var text = lower([d.name, d.id, d.type, (d.groups || []).join(" "), (d.inRooms || []).join(" ")].join(" "));
    return lower(S.find).split(/\s+/).every(function (w) { return text.indexOf(w) >= 0; });
  }
  function kindOf(d) { return KINDS[d.kind] || "other"; }

  function tabs() {
    var list = [["open", t("without"), data.unassigned.length], ["all", t("all"), allDevices().length]];
    if (data.no_room.length || S.view === "none") list.push(["none", t("noRoom"), data.no_room.length]);
    root.find(".ho-tabs").html(list.map(function (v) {
      return button("view", esc(v[1]) + " " + v[2], "ho-tab" + (S.view === v[0] ? " on" : ""), attr("view", v[0]));
    }).join(""));
  }

  function list() {
    var found = inView().filter(matches), h = "", kinds = {};
    if (S.view === "room") {
      var room = roomOf(S.room);
      h += '<div class="ho-sec">' + esc(room.name) + " <span>" + esc(count(room.devices.length)) + "</span></div>";
      h += S.edit === "rename" ? editor(room.name) : '<div class="ho-tools">' + button("rename", esc(t("rename"))) +
        (room.devices.length || room.reason !== "user" ? button("kind", esc(t("isGroup")), "ho-b", attr("kind", "technical") + attr("room", room.name))
          : button("kind", esc(t("remove")), "ho-b", attr("kind", "auto") + attr("room", room.name))) + "</div>";
    }
    found.forEach(function (d) { kinds[kindOf(d)] = (kinds[kindOf(d)] || 0) + 1; });
    if (S.kind && !kinds[S.kind]) S.kind = "";
    if (S.kind) found = found.filter(function (d) { return kindOf(d) === S.kind; });
    var order = KIND_ORDER.filter(function (k) { return kinds[k]; });
    if (found.length) {
      h += '<div class="ho-kinds">' + (order.length > 1 ? order.map(function (k) {
        return button("filter", esc(t(k, null, "kinds")) + " " + kinds[k], "ho-kind" + (S.kind === k ? " on" : ""), attr("kind", k));
      }).join("") : "") + (found.length < 2 && !pickedIds().length ? "" : button(pickedIds().length ? "clear" : "all", esc(pickedIds().length ? t("deselect") : t("selectAll", { n: found.length })), "ho-link")) + "</div>";
    }
    if (S.view === "open") h += openList(found);
    else if (S.view === "all") h += roomList(found);
    else h += grid(found);
    if (!found.length) {
      var key = S.find ? "nothing" : { open: "done", room: "empty" }[S.view] || "nothing";
      h += '<div class="ho-empty">' + esc(t(key)) + "</div>";
    }
    root.find(".ho-list").html(h);
  }
  function openList(found) {
    var groups = {}, h = "", rest = [], n = 0;
    found.forEach(function (d) {
      if (d.suggestion && !S.wrong[d.id]) { (groups[d.suggestion] = groups[d.suggestion] || []).push(d); n++; } else rest.push(d);
    });
    if (n) {
      var filtered = S.find || S.kind;
      h += section(t("suggestions"), n, filtered ? "" : button("accept", esc(t("accept", { n: n })), "ho-b p"));
      Object.keys(groups).sort(function (a, b) { return lower(a) < lower(b) ? -1 : 1; }).forEach(function (r) {
        var devs = groups[r];
        h += '<div class="ho-sug">' + button("take", icon("check") + esc(t("toRoom", { r: r })), "ho-b", attr("room", r) + attr("devs", JSON.stringify(ids(devs)))) +
          '<div class="ho-grid">' + devs.map(function (d) {
            return tile(d, button("wrong", icon("close"), "ho-x", attr("id", d.id) + ' title="' + esc(t("wrong")) + '" aria-label="' + esc(t("wrong")) + '"'));
          }).join("") + "</div></div>";
      });
      if (rest.length) h += section(t("rest"), rest.length);
    }
    return h + (rest.length ? grid(rest) : "");
  }
  function roomList(found) {
    var h = "", inRoom = {}, open = [];
    found.forEach(function (d) {
      if (d.inRooms) (inRoom[d.inRooms[0]] = inRoom[d.inRooms[0]] || []).push(d); else open.push(d);
    });
    if (open.length) h += section(t("without"), open.length) + grid(open);
    data.rooms.forEach(function (r) {
      if (inRoom[r.name]) h += section(r.name, inRoom[r.name].length) + grid(inRoom[r.name]);
    });
    return h;
  }

  function editor(value) {
    var label = groupMode() ? "groupName" : "newName";
    return '<div class="ho-edit"><input type="text" class="ho-name" maxlength="40" value="' + esc(value) + '" placeholder="' + esc(t(label)) + '" aria-label="' + esc(t(label)) + '">' +
      button("saveName", esc(t("ok")), "ho-b p") + button("cancelName", icon("close"), "ho-b", ' aria-label="' + esc(t("cancel")) + '"') + "</div>";
  }
  function hits() {
    if (!S.typed) return [];
    return (groupMode() ? data.technical : data.rooms).filter(function (r) { return lower(r.name).indexOf(S.typed) === 0; });
  }
  function side() {
    var picked = pickedIds(), n = picked.length, hit = hits(), groups = groupMode();
    var inRoom = n && allDevices().some(function (d) { return S.picked[d.id] && d.inRooms; });
    var noRoom = n && data.no_room.some(function (d) { return S.picked[d.id]; });
    var h = '<div class="ho-st"><span>' + esc(!n ? t("rooms") + " (" + data.rooms.length + ")" : groups ? t(n === 1 ? "chosenGroup1" : "chosenGroup", { n: n, d: named(picked) }) : n === 1 ? t("chosen1", { d: named(picked) }) : t("chosen", { n: n })) + "</span>" +
      (n ? button("clear", icon("close"), "ho-x", ' title="' + esc(t("deselect")) + '" aria-label="' + esc(t("deselect")) + '"') : "") + "</div>";
    h += '<div class="ho-rooms">' + (groups ? data.technical : data.rooms).map(function (r) {
      var inside = groups ? picksIn(r.name) : 0;
      var cls = "ho-room" + ((n ? inside === n : S.view === "room" && S.room === r.name) ? " on" : "") + (S.typed ? (r === hit[0] ? " hit" : hit.indexOf(r) < 0 ? " dim" : "") : "");
      return button("room", (inside ? icon(inside === n ? "check" : "remove") : "") + "<span>" + esc(r.name) + "</span><i>" + (groups ? r.count : r.devices.length) + "</i>", cls, attr("room", r.name) + (groups ? ' aria-pressed="' + (inside === n ? "true" : inside ? "mixed" : "false") + '"' : "") + ' title="' + esc(r.name) + '"');
    }).join("") + "</div>";
    h += S.edit === "new" ? editor("") : "";
    h += '<div class="ho-acts">' + (S.edit === "new" ? "" : button("new", icon("add") + esc(t(groups ? "newGroup" : "newRoom")))) +
      (inRoom ? button("takeOut", esc(t("takeOut"))) : "") +
      (n ? button("needs", esc(t(noRoom ? "needsRoom" : "noRoom")), "ho-b", attr("needed", noRoom ? 1 : "")) : "") + "</div>";
    if (n) h += '<div class="ho-key">' + esc(t(groups ? "keysGroup" : "keys")) + "</div>";
    else if (data.unassigned.length) h += '<div class="ho-key">' + esc(t("help")) + "</div>";
    var box = root.find(".ho-side"), top = box.scrollTop(), across = box.find(".ho-rooms").scrollLeft();
    if (n && !box.hasClass("sel")) {
      // the line with the rooms becomes the sheet, a pale copy keeps its place
      root.find(".ho-ghost").html(box.css("position") === "static" ? box.html() : "");
      setRest(0);
    }
    box.toggleClass("sel", n > 0).html(h).scrollTop(top).find(".ho-rooms").scrollLeft(across);
    root.toggleClass("picking", n > 0);
  }

  // rooms and groups fhempy isn't sure about
  function asks() {
    var list = data.rooms.concat(data.technical).filter(function (r) { return !r.sure; });
    var shown = S.questions ? list : list.slice(0, MAX_QUESTIONS);
    root.find(".ho-asks").html(!list.length || S.view !== "open" ? "" : '<div class="ho-ask"><b>' + esc(t("ask")) + "</b>" + shown.map(function (r) {
      var examples = r.devices ? r.devices.map(function (d) { return d.name; }) : r.examples;
      return '<div class="ho-q"><span class="ho-tx"><b>' + esc(r.name) + "</b><i>" + esc(count(r.devices ? r.devices.length : r.count) + (examples.length ? ": " + examples.slice(0, 4).join(", ") : "")) + "</i></span>" +
        button("kind", esc(t("yes")), "ho-b", attr("kind", "real") + attr("room", r.name)) + button("kind", esc(t("no")), "ho-b", attr("kind", "technical") + attr("room", r.name)) + "</div>";
    }).join("") + (list.length > shown.length ? button("questions", esc(t("more", { n: list.length - shown.length })), "ho-link") : "") + "</div>");
  }
  function groups() {
    root.find(".ho-tech").prop("open", S.groups).html("<summary>" + esc(t("groups")) + " <span>" + data.technical.length + "</span></summary><p>" + esc(t("groupsHelp")) + '</p><div class="ho-grid">' +
      data.technical.map(function (g) {
        return '<div class="ho-dev" title="' + esc((g.examples || []).join(", ")) + '"><span class="ho-tx"><b>' + esc(g.name) + "</b><i>" + esc(count(g.count) + " · " + t(g.reason, null, "reasons")) + "</i></span>" +
          button("kind", esc(t("isRoom")), "ho-link", attr("kind", "real") + attr("room", g.name)) + "</div>";
      }).join("") + "</div>");
  }

  // a device in view stays where it is while the list around it changes
  function anchor() {
    var found = null;
    root.find(".ho-list .ho-dev").each(function () {
      var box = this.getBoundingClientRect();
      if (box.top >= 0 && box.top < window.innerHeight && !$(this).closest(".ho-sug").length) { found = { id: $(this).attr("data-dev"), top: box.top }; return false; }
    });
    return found;
  }
  // The list doesn't move when devices are chosen and the sheet with the rooms
  // opens or closes (on a phone the line with the rooms is gone meanwhile)
  function steady(change) {
    var tiles = root.find(".ho-list .ho-dev").get(), inView = function (box) {
      var at = box.getBoundingClientRect();
      return at.top >= 0 && at.top < window.innerHeight;
    };
    var tile = tiles.filter(function (box) { return $(box).attr("data-dev") === S.last && inView(box); })[0] || tiles.filter(inView)[0];
    var id = tile && $(tile).attr("data-dev"), top = tile && tile.getBoundingClientRect().top;
    change();
    var now = id && tileOf(id);
    if (!now) return;
    var moved = function () { return Math.round(now.getBoundingClientRect().top - top); };
    if (moved()) scroller().scrollBy(0, moved());
    // the end of the page came closer: it keeps the room the sheet had
    if (moved() > 0) { setRest(rest + moved()); scroller().scrollBy(0, moved()); }
  }
  // Fresh UI scrolls the body on a phone, not the window
  function scroller() {
    var scrolls = function (box) { return /auto|scroll/.test(getComputedStyle(box).overflowY); };
    // overflow of the body counts for the window unless html has its own
    return scrolls(document.body) && getComputedStyle(document.documentElement).overflowY !== "visible" ? document.body : document.scrollingElement;
  }
  var rest = 0;
  function setRest(px) {
    rest = Math.max(0, px);
    root[0].style.setProperty("--ho-rest", rest + "px");
  }
  // not needed any more as soon as the user scrolls up
  function dropRest() {
    if (!rest) return;
    var page = scroller();
    setRest(Math.min(rest, page.scrollTop + page.clientHeight - page.scrollHeight + rest));
  }
  function render() {
    var scrolled = root[0].getBoundingClientRect().top < 0, keep = scrolled ? anchor() : null;
    head(); asks(); tabs(); list(); side(); groups();
    if (keep) {
      var now = tileOf(keep.id);
      if (now && !$(now).closest(".ho-sug").length) scroller().scrollBy(0, now.getBoundingClientRect().top - keep.top);
    }
  }
  function tileOf(id) {
    return root.find(".ho-list .ho-dev").filter(function () { return $(this).attr("data-dev") === id; })[0];
  }
  // only the marks change, the tiles stay the same elements (drag, focus)
  function picksChanged() {
    steady(showPicks);
  }
  function showPicks() {
    if (!pickedIds().length && fresh) { receive(fresh); return; }
    root.find(".ho-list .ho-dev").each(function () {
      var on = !!S.picked[$(this).attr("data-dev")];
      $(this).toggleClass("sel", on).attr("aria-checked", on);
    });
    var n = pickedIds().length;
    root.find(".ho-kinds .ho-link").attr("data-act", n ? "clear" : "all").text(n ? t("deselect") : t("selectAll", { n: root.find(".ho-list .ho-dev").length }));
    root.find(".ho-toasts").empty();
    side();
  }
  function toast(text, noUndo) {
    clearTimeout(toastTimer);
    root.find(".ho-toasts").html('<div class="ho-toast" role="status"><span>' + esc(text) + "</span>" + (noUndo ? "" : button("undo", esc(t("undo")), "")) + "</div>");
    toastTimer = setTimeout(function () { root.find(".ho-toasts").empty(); }, TOAST_TIME);
  }

  // --- events ----------------------------------------------------------------

  function pick(id, range) {
    if (range && S.last) {
      var shown = root.find(".ho-list .ho-dev").map(function () { return $(this).attr("data-dev"); }).get();
      var a = shown.indexOf(S.last), b = shown.indexOf(id);
      if (a >= 0 && b >= 0) shown.slice(Math.min(a, b), Math.max(a, b) + 1).forEach(function (x) { S.picked[x] = true; });
    } else if (S.picked[id]) delete S.picked[id];
    else S.picked[id] = true;
    S.last = id; S.typed = "";
    picksChanged();
    loadValues();
    // on a phone the sheet with the rooms must not cover the device
    var box = tileOf(id), sheet = root.find(".ho-side.sel")[0];
    if (box && sheet && getComputedStyle(sheet).position === "fixed") {
      var hidden = box.getBoundingClientRect().bottom + 8 - sheet.getBoundingClientRect().top;
      if (hidden > 0) scroller().scrollBy({ top: hidden, behavior: "smooth" });
    }
  }

  var ACTIONS = {
    undo: takeBack,
    clear: clearPicked,
    accept: acceptAll,
    take: function (b) { assign(b.attr("data-room"), JSON.parse(b.attr("data-devs"))); },
    identify: function (b) {
      var id = b.attr("data-id");
      if (b.attr("data-how") !== "ask") { identify(id); return; }
      clearTimeout(toastTimer);
      root.find(".ho-toasts").html('<div class="ho-toast" role="alertdialog"><span>' + esc(t("askSwitch", { d: named([id]) })) + "</span>" +
        button("switch", esc(t("doSwitch")), "", attr("id", id)) + button("noSwitch", esc(t("cancel")), "") + "</div>");
    },
    switch: function (b) { identify(b.attr("data-id")); },
    noSwitch: function () { root.find(".ho-toasts").empty(); },
    wrong: function (b) { S.wrong[b.attr("data-id")] = true; render(); },
    view: function (b) { open(b.attr("data-view")); },
    filter: function (b) { S.kind = S.kind === b.attr("data-kind") ? "" : b.attr("data-kind"); S.last = ""; render(); },
    all: function () { root.find(".ho-list .ho-dev").each(function () { S.picked[$(this).attr("data-dev")] = true; }); picksChanged(); },
    room: function (b) { if (pickedIds().length) put(b.attr("data-room")); else open("room", b.attr("data-room")); },
    kind: function (b) {
      var room = b.attr("data-room"), kind = b.attr("data-kind");
      run([{ op: "kind", room: room, kind: kind }], room + ": " + t({ real: "isRoom", technical: "isGroup", auto: "remove" }[kind]));
    },
    questions: function () { S.questions = true; asks(); },
    rename: function () { S.edit = "rename"; list(); side(); root.find(".ho-name").trigger("focus").trigger("select"); },
    new: function () { S.edit = "new"; side(); root.find(".ho-name").trigger("focus"); },
    saveName: function () { saveName(root.find(".ho-name").val()); },
    cancelName: function () { S.edit = ""; if (fresh) receive(fresh); else render(); },
    takeOut: function () { assign(""); },
    needs: function (b) {
      var needed = !!b.attr("data-needed"), list = pickedIds();
      var ops = [{ op: "needs_room", devices: list, needed: needed }];
      // out of its rooms first, otherwise it still is in one
      if (!needed && allDevices().some(function (d) { return S.picked[d.id] && d.inRooms; })) ops.unshift({ op: "move", devices: list, room: "" });
      run(ops, t(needed ? "markedYes" : "markedNo", { d: named(list) }));
    }
  };

  function keys(e) {
    if (!document.contains(root[0])) { $(document).off(".fhempyRooms"); document.removeEventListener("keydown", keys, true); return; }
    if (!data || !root.is(":visible") || $(e.target).is("input,textarea,select,[contenteditable]")) return;
    var used = true, picking = pickedIds().length > 0, mod = e.ctrlKey || e.metaKey;
    if (mod && !e.shiftKey && lower(e.key) === "z" && undo.length) takeBack();
    else if (mod && lower(e.key) === "a" && picking) ACTIONS.all();
    else if (mod || e.altKey) used = false;
    else if (e.key === " " && $(e.target).is(".ho-dev[data-dev]")) pick($(e.target).attr("data-dev"), e.shiftKey);
    else if (!picking) used = false;
    else if (e.key === "Escape") { if (S.typed) { S.typed = ""; side(); } else clearPicked(); }
    else if (e.key === "Enter" && hits().length) put(hits()[0].name);
    else if (e.key === "Backspace" && S.typed) { S.typed = S.typed.slice(0, -1); side(); }
    else if (e.key.length === 1 && e.key !== " ") {
      var before = S.typed;
      S.typed += lower(e.key);
      // no room starts like this: the letter begins a new search
      if (!hits().length) { S.typed = lower(e.key); if (!hits().length) S.typed = before; }
      side();
    } else used = false;
    if (used) { e.preventDefault(); e.stopPropagation(); }
  }

  // press and hold on a device, or the right mouse button, shows what it reports
  var HOLD_TIME = 600, held = null, touching = false;
  function hold() {
    var timer = 0, x = 0, y = 0, from = 0, shown = false;
    var stop = function () { clearTimeout(timer); timer = 0; };
    root.on("pointerdown", ".ho-dev[data-dev]", function (e) {
      var o = e.originalEvent, id = $(this).attr("data-dev");
      stop();
      shown = false; x = o.clientX; y = o.clientY; touching = o.pointerType !== "mouse"; from = scroller().scrollTop;
      if (o.button !== 0 || $(e.target).closest("button").length) return;
      timer = setTimeout(function () {
        shown = true;
        if (navigator.vibrate && touching) navigator.vibrate(15);
        info(id);
      }, HOLD_TIME);
    });
    root.on("pointermove", function (e) { if (Math.abs(e.originalEvent.clientX - x) + Math.abs(e.originalEvent.clientY - y) > 10) stop(); });
    root.on("pointerup pointercancel dragstart", stop);
    // the page scrolls under the finger, a list beside it doesn't matter
    document.addEventListener("scroll", function () { if (timer && Math.abs(scroller().scrollTop - from) > 4) stop(); }, true);
    root.on("contextmenu", ".ho-dev[data-dev]", function (e) {
      if (e.shiftKey || $(e.target).closest("button").length) return;
      e.preventDefault();
      stop();
      if (!held) { shown = touching; info($(this).attr("data-dev")); }
    });
    // letting go is no tap on the device and none beside the popup, which would close it
    root[0].addEventListener("touchend", function (e) { if (shown && e.cancelable) { shown = false; e.preventDefault(); } }, { passive: false });
    root[0].addEventListener("click", function (e) {
      if (!shown) return;
      shown = false;
      e.preventDefault(); e.stopPropagation();
    }, true);
  }

  function bind() {
    root.off();
    root.on("click", "button[data-act]", function (e) {
      e.preventDefault(); e.stopPropagation();
      ACTIONS[$(this).attr("data-act")]($(this));
    });
    hold();
    root.on("click", ".ho-dev[data-dev]", function (e) { pick($(this).attr("data-dev"), e.shiftKey); });
    root.on("input", ".ho-find", function () { S.find = $(this).val().trim(); S.last = ""; list(); });
    root.on("keydown", ".ho-find", function (e) {
      if (e.key === "Enter") { e.preventDefault(); ACTIONS.all(); this.blur(); }
      if (e.key === "Escape" && S.find) { S.find = ""; $(this).val(""); list(); }
    });
    root.on("keydown", ".ho-name", function (e) {
      if (e.key === "Enter") { e.preventDefault(); saveName($(this).val()); }
      if (e.key === "Escape") { e.stopPropagation(); ACTIONS.cancelName(); }
    });
    // "toggle" doesn't bubble
    root.find(".ho-tech")[0].addEventListener("toggle", function () { S.groups = this.open; });
    root.on("dragstart", ".ho-dev[data-dev]", function (e) {
      var id = $(this).attr("data-dev"), transfer = e.originalEvent.dataTransfer;
      held = { id: id, picked: S.picked, last: S.last, moved: false, x: e.originalEvent.screenX, y: e.originalEvent.screenY };
      if (!S.picked[id]) { S.picked = {}; S.picked[id] = true; S.last = id; }
      var ghost = $('<div class="ho-drag">').text(named(pickedIds())).appendTo("body");
      transfer.setData("text/plain", id);
      transfer.effectAllowed = "move";
      transfer.setDragImage(ghost[0], 12, 12);
      // Chrome stops the drag when the page changes in dragstart
      setTimeout(function () { ghost.remove(); picksChanged(); }, 0);
    });
    root.on("drag", ".ho-dev[data-dev]", function (e) {
      var o = e.originalEvent;
      // 0, 0: the browser doesn't tell the position at the end
      if (held && (o.screenX || o.screenY) && Math.abs(o.screenX - held.x) + Math.abs(o.screenY - held.y) > 12) held.moved = true;
    });
    // Android starts to drag when a finger rests on a device: not moved, so it was only held
    root.on("dragend", ".ho-dev[data-dev]", function () {
      var was = held;
      held = null;
      if (!was || was.moved || !touching) return;
      S.picked = was.picked; S.last = was.last;
      picksChanged();
      info(was.id);
    });
    root.on("dragover", ".ho-room", function (e) { e.preventDefault(); $(this).addClass("over"); });
    root.on("dragleave", ".ho-room", function () { $(this).removeClass("over"); });
    root.on("drop", ".ho-room", function (e) { e.preventDefault(); if (pickedIds().length) put($(this).attr("data-room")); });
    document.addEventListener("keydown", keys, true);
    // true: also the body, which Fresh UI scrolls
    document.addEventListener("scroll", dropRest, true);
    document.addEventListener("freshUiDevices", function (e) { if (document.contains(root[0])) iconsChanged(e.detail); });
    $(document).off(".fhempyRooms").on("visibilitychange.fhempyRooms", function () { if (document.contains(root[0])) { loadValues(); askChanged(); } });
  }

  css();
  root.html('<div class="ho-empty">' + esc(t("loading")) + "</div>");
  api.call("get " + device + " overview", function (answer) {
    if (answer.lang) api.lang = answer.lang;
    if (answer.rooms && answer.no_room) { frame(); bind(); }
    receive(answer);
    if (data) { loadValues(true); loadIcons(); listen(); }
  });
}
