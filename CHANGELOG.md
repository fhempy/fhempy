# CHANGELOG

<!-- version list -->

## v3.1.2 (2027-01-02)

### Bug Fixes

- **fresh_ui**: No answer times of FHEM in the user mode
  ([#1613](https://github.com/fhempy/fhempy/pull/1613),
  [`a3be336`](https://github.com/fhempy/fhempy/commit/a3be336c11669db79f64755ae461beb54c726d4e))

### Features

- **fresh_ui**: Sort the devices inside a group by drag and drop in every room
  ([#1612](https://github.com/fhempy/fhempy/pull/1612),
  [`29eae9c`](https://github.com/fhempy/fhempy/commit/29eae9c2fe9cae9eee92d78fa720d263f332597a))

- **system_monitor**: RAM of FHEM, fhempy and the top 3 modules
  ([#1614](https://github.com/fhempy/fhempy/pull/1614),
  [`b9ff0f3`](https://github.com/fhempy/fhempy/commit/b9ff0f3435e555c0af3acd7f6148cdfabcd59118))


## v3.1.1 (2027-01-01)

### Bug Fixes

- **home_organizer**: Keep the list in place when the rooms open on a phone
  ([#1608](https://github.com/fhempy/fhempy/pull/1608),
  [`f007190`](https://github.com/fhempy/fhempy/commit/f0071903e462781a22e56fa061a8be9d037d0618))

### Documentation

- **docker**: Describe the first setup and updates with containers
  ([#1611](https://github.com/fhempy/fhempy/pull/1611),
  [`7feec56`](https://github.com/fhempy/fhempy/commit/7feec5624efe2bac292afcc6c84e10feb73cd6e8))

### Features

- **home_organizer**: Press and hold shows readings and attributes
  ([#1610](https://github.com/fhempy/fhempy/pull/1610),
  [`301232c`](https://github.com/fhempy/fhempy/commit/301232cd8351425b351672f6bfec4f1176f938a7))

- **home_organizer**: Put devices which need no room into technical groups
  ([#1609](https://github.com/fhempy/fhempy/pull/1609),
  [`d7608d7`](https://github.com/fhempy/fhempy/commit/d7608d740ff0c95e747d794fc8e083d438b8f5fa))


## v3.1.0 (2027-01-01)

### Bug Fixes

- **fresh_ui**: Chart values stand in the tooltip on phones too
  ([#1602](https://github.com/fhempy/fhempy/pull/1602),
  [`9c97f93`](https://github.com/fhempy/fhempy/commit/9c97f9304cdb6166bb07ca052b5d6d41cf009921))

- **fresh_ui**: Compare list of charts shows without typing
  ([#1603](https://github.com/fhempy/fhempy/pull/1603),
  [`bb4dabd`](https://github.com/fhempy/fhempy/commit/bb4dabd283462cad659b5a14b46876f194276211))

### Features

- **fresh_ui**: Sort the menu into rooms, functions and system
  ([#1606](https://github.com/fhempy/fhempy/pull/1606),
  [`2d295d7`](https://github.com/fhempy/fhempy/commit/2d295d7e1cb24f2355222a46099b21a6bc7aa7e7))

- **radio**: Internet radio with favorites, sleep timer and speakers
  ([#1605](https://github.com/fhempy/fhempy/pull/1605),
  [`544699c`](https://github.com/fhempy/fhempy/commit/544699c71b987cfcd3708e07e5280e8287750935))


## v3.0.3 (2027-01-01)

### Bug Fixes

- **fresh_ui**: Attribute icon is shown for dimmable lights too
  ([#1601](https://github.com/fhempy/fhempy/pull/1601),
  [`9e68e7d`](https://github.com/fhempy/fhempy/commit/9e68e7d5e9624867c1b10c49448d864f23fa8178))


## v3.0.2 (2027-01-01)

### Bug Fixes

- **bindingsio**: New default devStateIcon without a restart of FHEM
  ([#1599](https://github.com/fhempy/fhempy/pull/1599),
  [`d69a0db`](https://github.com/fhempy/fhempy/commit/d69a0db2e63bfe81afcba0665e0a64ae9930a3d3))

### Features

- **fresh_ui**: Main values of a device as tiles on its page
  ([#1600](https://github.com/fhempy/fhempy/pull/1600),
  [`d65e80f`](https://github.com/fhempy/fhempy/commit/d65e80f666d979fc479fd4b1f60fcd00c5582596))

- **ha_integration**: Only the devices of an integration are in FHEM
  ([#1598](https://github.com/fhempy/fhempy/pull/1598),
  [`7d4dcc1`](https://github.com/fhempy/fhempy/commit/7d4dcc18bc05d58e17c8d4351f23ea1382cb7055))


## v3.0.1 (2026-12-31)

### Bug Fixes

- **core**: Page of a new device appears without a reload
  ([#1594](https://github.com/fhempy/fhempy/pull/1594),
  [`c865570`](https://github.com/fhempy/fhempy/commit/c86557015df3dfabd2dfbb7c0ee079dc438934c8))

- **fresh_ui**: Scrolling over a slider no longer moves it
  ([#1593](https://github.com/fhempy/fhempy/pull/1593),
  [`a389244`](https://github.com/fhempy/fhempy/commit/a389244f4aa3ec14592a17ce5fa5d003bc896e6d))

- **fresh_ui**: Show the set value beside a slider while it is moved
  ([#1592](https://github.com/fhempy/fhempy/pull/1592),
  [`226203e`](https://github.com/fhempy/fhempy/commit/226203e33e16603b32c85d4d062e8b244865fe19))

- **ha_integration**: Show only the devices in the rooms, not the integration too
  ([#1591](https://github.com/fhempy/fhempy/pull/1591),
  [`bd22a4a`](https://github.com/fhempy/fhempy/commit/bd22a4a72de6040c070b417a60f1046ca101676c))

### Features

- **bindingsio**: State and buttons in the style of Material Design 3
  ([#1590](https://github.com/fhempy/fhempy/pull/1590),
  [`2b83578`](https://github.com/fhempy/fhempy/commit/2b8357853b60203f253d31f4260140fc7e8ed68e))

- **ha_integration**: Change the details of an account or device
  ([#1596](https://github.com/fhempy/fhempy/pull/1596),
  [`6801a2e`](https://github.com/fhempy/fhempy/commit/6801a2e22e74e33c13e4dc3155be407dd1155b14))

- **ha_integration**: Parts of an account, e.g. places, can be added
  ([#1597](https://github.com/fhempy/fhempy/pull/1597),
  [`4bb8e88`](https://github.com/fhempy/fhempy/commit/4bb8e88f2cb14d5e0b2b087c85dfd841efa4bed9))


## v3.0.0 (2026-12-31)

### Bug Fixes

- **core**: Don't log every SSH command ([#1587](https://github.com/fhempy/fhempy/pull/1587),
  [`a899d25`](https://github.com/fhempy/fhempy/commit/a899d2544595de71e7e02f2929608e3786bbe1da))

- **core**: Stop updates and package installs before the memory runs out
  ([#1578](https://github.com/fhempy/fhempy/pull/1578),
  [`c3f439f`](https://github.com/fhempy/fhempy/commit/c3f439f50aeb3f53e2bb2490e20d091a126e314d))

- **fresh_ui**: Groups stay open while they are moved with the mouse
  ([#1572](https://github.com/fhempy/fhempy/pull/1572),
  [`8f602a7`](https://github.com/fhempy/fhempy/commit/8f602a774ae5fca0108834507d08b712243ab6b7))

- **fresh_ui**: Own icon in the attribute icon is shown
  ([#1567](https://github.com/fhempy/fhempy/pull/1567),
  [`de21f09`](https://github.com/fhempy/fhempy/commit/de21f0979bd03f7493a2cec1e827ddc88c01c27c))

- **fresh_ui**: Room and group in the settings open the attribute dialog
  ([#1582](https://github.com/fhempy/fhempy/pull/1582),
  [`76e0923`](https://github.com/fhempy/fhempy/commit/76e09237e4242dbfe0f9d02aa0dfe0bd6c70f2c1))

- **googlecast**: Playing leaves no connections and controllers behind
  ([#1562](https://github.com/fhempy/fhempy/pull/1562),
  [`b734c2d`](https://github.com/fhempy/fhempy/commit/b734c2da5c2a02512460eb4186d51732660ec20e))

- **gree_climate**: Update greeclimate to 4.4.0
  ([#1546](https://github.com/fhempy/fhempy/pull/1546),
  [`73f361c`](https://github.com/fhempy/fhempy/commit/73f361c867ac189787a404ba759004b4544253fb))

- **ha_integration**: Close downloads outside of the event loop
  ([#1583](https://github.com/fhempy/fhempy/pull/1583),
  [`293b0c5`](https://github.com/fhempy/fhempy/commit/293b0c5e3904f7313a0597a11a468703ea7ac5e2))

- **ha_integration**: Find UPnP devices in the network again at every start
  ([#1588](https://github.com/fhempy/fhempy/pull/1588),
  [`a39bd93`](https://github.com/fhempy/fhempy/commit/a39bd9315e61161160be9e314d508a2effbc1844))

- **ha_integration**: Install the libraries some integrations take for granted
  ([#1586](https://github.com/fhempy/fhempy/pull/1586),
  [`b28fd73`](https://github.com/fhempy/fhempy/commit/b28fd73f6cb1dfcc435b0e30ff7ff031349599e0))

- **ha_integration**: Roborock login without a country, show why a setup failed
  ([#1589](https://github.com/fhempy/fhempy/pull/1589),
  [`36eb7bb`](https://github.com/fhempy/fhempy/commit/36eb7bb5cf863e599284c8f30609d996b10d6a5b))

- **ha_integration**: Setup dialogs no longer get stuck at "Next"
  ([#1585](https://github.com/fhempy/fhempy/pull/1585),
  [`9cc0007`](https://github.com/fhempy/fhempy/commit/9cc0007aea5a3b4e788d06de25f58da0ff929942))

- **ha_integration**: Start without an integration which has cameras
  ([#1554](https://github.com/fhempy/fhempy/pull/1554),
  [`d98e8cb`](https://github.com/fhempy/fhempy/commit/d98e8cb36b5ee5c3b63b9138d6dffdca0423a95f))

- **installer**: Keep a small Raspberry Pi reachable during the installation
  ([#1577](https://github.com/fhempy/fhempy/pull/1577),
  [`36ec2d8`](https://github.com/fhempy/fhempy/commit/36ec2d88d5f9057580113c95aaf75b09521a7a24))

- **matter_bridge**: Deleted device doesn't stay in memory
  ([#1563](https://github.com/fhempy/fhempy/pull/1563),
  [`fecf8fa`](https://github.com/fhempy/fhempy/commit/fecf8faf26ba819b8d379e15a19a4e9e8e7d4a92))

- **remote_access**: Stricter password check of FHEMWEB
  ([#1579](https://github.com/fhempy/fhempy/pull/1579),
  [`04f5b37`](https://github.com/fhempy/fhempy/commit/04f5b37103f43ec9d54a3701d41ab5e23edb27cb))

- **spotify**: Update spotipy to 2.26.1 ([#1547](https://github.com/fhempy/fhempy/pull/1547),
  [`5df3f2e`](https://github.com/fhempy/fhempy/commit/5df3f2e0dc74506ef645bbdac44a495e8301a9ec))

- **tibber**: Update pyTibber to 0.41.0 ([#1549](https://github.com/fhempy/fhempy/pull/1549),
  [`6d6404d`](https://github.com/fhempy/fhempy/commit/6d6404db4f70a394b2181b859847f69a7c23b10e))

- **tibber**: Update pyTibber to 0.41.0 ([#1548](https://github.com/fhempy/fhempy/pull/1548),
  [`5e6c69f`](https://github.com/fhempy/fhempy/commit/5e6c69f71105e1775f27a5490f51cc21dffb1634))

- **tibber**: Use the new pyTibber live stream and price API
  ([#1549](https://github.com/fhempy/fhempy/pull/1549),
  [`6d6404d`](https://github.com/fhempy/fhempy/commit/6d6404db4f70a394b2181b859847f69a7c23b10e))

- **timeline**: Move databases of older versions into the current format
  ([#1571](https://github.com/fhempy/fhempy/pull/1571),
  [`35b6721`](https://github.com/fhempy/fhempy/commit/35b6721ed0e7b5ec6b9d61d3b30871b873e59fbf))

- **wireguard**: Update zxing-cpp to 3.2.3 ([#1545](https://github.com/fhempy/fhempy/pull/1545),
  [`2e17c02`](https://github.com/fhempy/fhempy/commit/2e17c02aaaebdb9f4c02e08fa2e000e6df3da2a3))

### Build System

- **deps**: Update markdown2 to 2.5.6 ([#1462](https://github.com/fhempy/fhempy/pull/1462),
  [`cb0916e`](https://github.com/fhempy/fhempy/commit/cb0916eea1aa3ec6f3512093a9c846533e26ef9d))

- **deps**: Update zeroconf to 0.154.1 ([#1461](https://github.com/fhempy/fhempy/pull/1461),
  [`7c34fa2`](https://github.com/fhempy/fhempy/commit/7c34fa2fdd62f70a6d7819e1c75a4779194db990))

### Features

- **autodiscovery**: Show the found devices right on the page
  ([#1584](https://github.com/fhempy/fhempy/pull/1584),
  [`197c026`](https://github.com/fhempy/fhempy/commit/197c026a98c9cfc8d9f50741ddf69cf6e9a79ac7))

- **autodiscovery**: Suggest integrations of Home Assistant for found devices
  ([#1554](https://github.com/fhempy/fhempy/pull/1554),
  [`d98e8cb`](https://github.com/fhempy/fhempy/commit/d98e8cb36b5ee5c3b63b9138d6dffdca0423a95f))

- **device_pages**: Web pages of devices inside FHEM
  ([#1575](https://github.com/fhempy/fhempy/pull/1575),
  [`064be84`](https://github.com/fhempy/fhempy/commit/064be844c59cd5fff4a1adb7bfb017a6ed07d5d2))

- **energy_manager**: Run devices with solar surplus or cheap power
  ([#1568](https://github.com/fhempy/fhempy/pull/1568),
  [`8bab9aa`](https://github.com/fhempy/fhempy/commit/8bab9aa82367ff5be8bd7e3041af5e8e632cce5e))

- **fresh_ui**: Move the groups of the rooms by dragging
  ([#1573](https://github.com/fhempy/fhempy/pull/1573),
  [`2f5489f`](https://github.com/fhempy/fhempy/commit/2f5489fa03e927ee1289fda43584dbbce7812e37))

- **fresh_ui**: Separate everyday use from settings, user and pro mode
  ([#1570](https://github.com/fhempy/fhempy/pull/1570),
  [`a0543c8`](https://github.com/fhempy/fhempy/commit/a0543c83e9c0227cad40bad3ebd0e14d35d819d3))

- **fresh_ui**: Unsaved changes are shown at the top of every page
  ([#1569](https://github.com/fhempy/fhempy/pull/1569),
  [`72eadf5`](https://github.com/fhempy/fhempy/commit/72eadf5a4ba5f475d4582ce83773d5b9f74001b1))

- **ha_integration**: Add integrations for HACS with their GitHub link
  ([#1566](https://github.com/fhempy/fhempy/pull/1566),
  [`b7b08e1`](https://github.com/fhempy/fhempy/commit/b7b08e1709385dbd1731a40f5f0c524ba4e5ee51))

- **ha_integration**: Cameras with detection, control and pictures
  ([#1550](https://github.com/fhempy/fhempy/pull/1550),
  [`dcc1d2b`](https://github.com/fhempy/fhempy/commit/dcc1d2b19f6bd2c11d302e399a893096e2859c6f))

- **ha_integration**: Live video, sound and talking for cameras
  ([#1551](https://github.com/fhempy/fhempy/pull/1551),
  [`9957745`](https://github.com/fhempy/fhempy/commit/9957745db96a48d65b0f67d4909892cc1d9197b4))

- **ha_integration**: Run Home Assistant integrations in FHEM
  ([#1544](https://github.com/fhempy/fhempy/pull/1544),
  [`cf44fec`](https://github.com/fhempy/fhempy/commit/cf44fecd79e8e7a1a3091352bb3956d26ae881e9))

- **ha_integration**: Watch the recordings of cameras
  ([#1553](https://github.com/fhempy/fhempy/pull/1553),
  [`e9f6ae8`](https://github.com/fhempy/fhempy/commit/e9f6ae89cf595fd15ad1cf839fce7bd74660829f))

- **home_organizer**: Assign many devices to rooms at once
  ([#1574](https://github.com/fhempy/fhempy/pull/1574),
  [`d0bbb4f`](https://github.com/fhempy/fhempy/commit/d0bbb4f543b719a0b4e52dbd75a6149a8aa06ab1))

- **installer**: Install FHEM and fhempy with one line in the terminal
  ([#1564](https://github.com/fhempy/fhempy/pull/1564),
  [`3647459`](https://github.com/fhempy/fhempy/commit/364745952ddbaaba4308dd0cfd72867e48e2128c))

- **installer**: Show tested integrations with a ribbon
  ([#1581](https://github.com/fhempy/fhempy/pull/1581),
  [`2e94413`](https://github.com/fhempy/fhempy/commit/2e94413a7b48bf6306a4b698065df872499859e2))

- **netzburgenland_smartmeter**: Normal bar chart in the Fresh UI
  ([#1576](https://github.com/fhempy/fhempy/pull/1576),
  [`cd1dd14`](https://github.com/fhempy/fhempy/commit/cd1dd147c70404de429f55e40ab5045f59650070))

- **system_monitor**: Show which module needs the memory of fhempy
  ([#1557](https://github.com/fhempy/fhempy/pull/1557),
  [`fb21b96`](https://github.com/fhempy/fhempy/commit/fb21b967f51677a926f66869ee4e2742558daec4))

- **xiaomi_camera**: Cameras of the Xiaomi Home app with live video
  ([#1552](https://github.com/fhempy/fhempy/pull/1552),
  [`d27e2ca`](https://github.com/fhempy/fhempy/commit/d27e2caa6a999423a5c669216a99fa9aa3a99840))

### Performance Improvements

- **core**: Fewer memory areas for threads, less memory left in gaps
  ([#1558](https://github.com/fhempy/fhempy/pull/1558),
  [`d687240`](https://github.com/fhempy/fhempy/commit/d687240acd175b910d5a275c263bddd9f2d6e40e))

- **core**: Last event values and log texts don't stay in memory
  ([#1560](https://github.com/fhempy/fhempy/pull/1560),
  [`324e695`](https://github.com/fhempy/fhempy/commit/324e695fda7c16f8b85b1c51d2616017a8bec068))

- **core**: Write less often to the SD card ([#1580](https://github.com/fhempy/fhempy/pull/1580),
  [`cee228c`](https://github.com/fhempy/fhempy/commit/cee228cb37442b8b14a6235f654dbd500ce18fda))

- **ha_integration**: Less memory and CPU for the Home Assistant integrations
  ([#1555](https://github.com/fhempy/fhempy/pull/1555),
  [`8a65ca1`](https://github.com/fhempy/fhempy/commit/8a65ca1ab27b201b19a0484b6581f71d62b91e4f))

- **habits**: Keep much less in memory ([#1556](https://github.com/fhempy/fhempy/pull/1556),
  [`fb6688e`](https://github.com/fhempy/fhempy/commit/fb6688e5e793866cc7e6ed00cd75437e9d67c53e))

- **habits**: Pairs of readings don't grow without limit
  ([#1561](https://github.com/fhempy/fhempy/pull/1561),
  [`d262cc7`](https://github.com/fhempy/fhempy/commit/d262cc7846538e426bed4462197fb5ac60aa26c3))

- **search**: Old device lists don't stay in memory
  ([#1559](https://github.com/fhempy/fhempy/pull/1559),
  [`1506088`](https://github.com/fhempy/fhempy/commit/15060887cf53126197c0ea9936d4f96080d77c8e))


## v2.39.3 (2026-12-28)

### Bug Fixes

- **bindingsio**: Fhempy gets FHEM's replies again with JSON::XS
  ([#1543](https://github.com/fhempy/fhempy/pull/1543),
  [`9b36bf7`](https://github.com/fhempy/fhempy/commit/9b36bf74d80538a327b162bf7b998d76beddf5aa))

- **core**: Fix SonarCloud security and reliability findings
  ([#1541](https://github.com/fhempy/fhempy/pull/1541),
  [`1174af4`](https://github.com/fhempy/fhempy/commit/1174af46cba60573b78a4a496a243b841727af98))

### Features

- **fresh_ui**: Move the groups of the start page by dragging
  ([#1540](https://github.com/fhempy/fhempy/pull/1540),
  [`17f20fa`](https://github.com/fhempy/fhempy/commit/17f20fad6a10d2ab5b87fd59de12e9ff8181a0ed))


## v2.39.2 (2026-12-27)

### Bug Fixes

- **doctor**: Measuring load spikes can't crash FHEM any more, faster check
  ([#1534](https://github.com/fhempy/fhempy/pull/1534),
  [`628ad8c`](https://github.com/fhempy/fhempy/commit/628ad8c5de7f42a8b7ea4a49e2eeba5dc8014d29))

- **fresh_ui**: The star of a favourite turns yellow
  ([#1538](https://github.com/fhempy/fhempy/pull/1538),
  [`3c322ef`](https://github.com/fhempy/fhempy/commit/3c322effb1c5a6c2250d4d3c71167f6074832bde))

### Features

- **core**: Choose the peer in "Install modules"
  ([#1536](https://github.com/fhempy/fhempy/pull/1536),
  [`703402a`](https://github.com/fhempy/fhempy/commit/703402a9202455555f580e03f5010aa18c20e0e2))

- **doctor**: Switch over BOSEST speakers right in the doctor
  ([#1537](https://github.com/fhempy/fhempy/pull/1537),
  [`9bd1fcc`](https://github.com/fhempy/fhempy/commit/9bd1fcc57a869a0ac45c2f174931b7d0977a165b))

- **fresh_ui**: Sort the favourites in your own order
  ([#1539](https://github.com/fhempy/fhempy/pull/1539),
  [`5c3bec6`](https://github.com/fhempy/fhempy/commit/5c3bec625befca2f51f0727eb8eec588ac5b0e86))

- **system_monitor**: Show model, CPU, memory and operating system
  ([#1535](https://github.com/fhempy/fhempy/pull/1535),
  [`5a06f95`](https://github.com/fhempy/fhempy/commit/5a06f9520ea156c11bcdb24103fa452a3d7b4e02))


## v2.39.1 (2026-12-26)

### Bug Fixes

- **alphaesscloud**: Events only for changed values
  ([#1522](https://github.com/fhempy/fhempy/pull/1522),
  [`e6e3134`](https://github.com/fhempy/fhempy/commit/e6e313498294ad7e38a6c735b9921b5e113199b6))

- **bindingsio**: Fhempy works with attr global encoding unicode
  ([#1529](https://github.com/fhempy/fhempy/pull/1529),
  [`9790c95`](https://github.com/fhempy/fhempy/commit/9790c957a4c16bc4f16745cfc4849b332a110315))

- **bose_soundtouch**: Switch over from BOSEST keeps rules, readings and all commands
  ([#1531](https://github.com/fhempy/fhempy/pull/1531),
  [`a7e1568`](https://github.com/fhempy/fhempy/commit/a7e15687a4b7d4e8b95044f1bd66f825072ab6c3))

- **core**: Install fhempy without adding it as FHEM update source
  ([#1501](https://github.com/fhempy/fhempy/pull/1501),
  [`5cb7506`](https://github.com/fhempy/fhempy/commit/5cb75064d2a6878230da298cf5938bc5f32c4563))

- **core**: Send readings bundled per device without waiting for FHEM
  ([#1503](https://github.com/fhempy/fhempy/pull/1503),
  [`8e5dbfa`](https://github.com/fhempy/fhempy/commit/8e5dbfa1f2e46594b6fa1e5edf70e41318f890e1))

- **dashboard**: History isn't empty while the timeline prepares its answer
  ([#1508](https://github.com/fhempy/fhempy/pull/1508),
  [`e8396bd`](https://github.com/fhempy/fhempy/commit/e8396bd3e398dae6e9e8684a37818248b24d43fa))

- **goodwe**: Events only for changed values ([#1521](https://github.com/fhempy/fhempy/pull/1521),
  [`8288183`](https://github.com/fhempy/fhempy/commit/82881834d845e2d7b84b7db3c2e5bfe072bac01d))

- **home_organizer, device_replace**: Pages wait for the answer instead of showing "?"
  ([#1530](https://github.com/fhempy/fhempy/pull/1530),
  [`4a54e25`](https://github.com/fhempy/fhempy/commit/4a54e250d122fe7565539523cc796c7665b15bee))

- **notifications**: Remove notifications as soon as their subject is done
  ([#1496](https://github.com/fhempy/fhempy/pull/1496),
  [`c08fcae`](https://github.com/fhempy/fhempy/commit/c08fcae5b1ec7acd768dd9db37c2a342a0818d15))

- **search**: Search answers every key right away
  ([#1500](https://github.com/fhempy/fhempy/pull/1500),
  [`5299df9`](https://github.com/fhempy/fhempy/commit/5299df93f5a10cd7cf5952ae28b9b746724cf114))

- **search**: Search works again after a request without an answer
  ([#1502](https://github.com/fhempy/fhempy/pull/1502),
  [`a993921`](https://github.com/fhempy/fhempy/commit/a993921de2ea489b71c7d6163e5135cd93f8301a))

- **timeline**: Duration of entries which go on after midnight
  ([#1507](https://github.com/fhempy/fhempy/pull/1507),
  [`283137e`](https://github.com/fhempy/fhempy/commit/283137e1fcd327ae66d7d660ac2e32cc3531bcc3))

- **timeline**: Show readings again which changed too often only for a while
  ([#1509](https://github.com/fhempy/fhempy/pull/1509),
  [`ec10f6e`](https://github.com/fhempy/fhempy/commit/ec10f6e77c3e4944eb52f9d8ef5e80177772b4a9))

- **tuya, tuya_cloud**: Spread requests, report only changed values
  ([#1526](https://github.com/fhempy/fhempy/pull/1526),
  [`19d4192`](https://github.com/fhempy/fhempy/commit/19d419299708f11902ad4445a545551dea99952e))

- **warema**: Open or closed right after the start, fewer events
  ([#1523](https://github.com/fhempy/fhempy/pull/1523),
  [`7029482`](https://github.com/fhempy/fhempy/commit/7029482cb976fed3b153f1a8316f0f86a0c1ef99))

- **zappi**: Energy of today was always 0, fewer events
  ([#1520](https://github.com/fhempy/fhempy/pull/1520),
  [`4e27ae0`](https://github.com/fhempy/fhempy/commit/4e27ae0d49d9bc83fbc90594f42651c75f1dfcf6))

- **zigbee2mqtt**: Create an own network key for new installations
  ([#1505](https://github.com/fhempy/fhempy/pull/1505),
  [`d7ce382`](https://github.com/fhempy/fhempy/commit/d7ce38247a5746089477a87eff588df02be89046))

### Features

- **bose_soundtouch**: Show the steps of the switch over from BOSEST and a way back
  ([#1533](https://github.com/fhempy/fhempy/pull/1533),
  [`fb2a6c9`](https://github.com/fhempy/fhempy/commit/fb2a6c9a9cdf6621b627d96a2911520e3f5df179))

- **dashboard**: Energy page shows GoodWe, RCT, Huawei and AlphaESS inverters
  ([#1518](https://github.com/fhempy/fhempy/pull/1518),
  [`6159b85`](https://github.com/fhempy/fhempy/commit/6159b85449fd75797d24ab6b889f22adda74f5f6))

- **dashboard**: Honest states, failed commands with retry, hold to unlock
  ([#1498](https://github.com/fhempy/fhempy/pull/1498),
  [`bcffb0d`](https://github.com/fhempy/fhempy/commit/bcffb0d37520e26c1f429aad8254ba91409a8bed))

- **doctor**: Measure and suggest what causes load spikes
  ([#1528](https://github.com/fhempy/fhempy/pull/1528),
  [`9e0e0f7`](https://github.com/fhempy/fhempy/commit/9e0e0f72b1808cb5963c631248dc06b0e02dab0e))

- **doctor**: Offer fast JSON (Cpanel::JSON::XS) for FHEM with one click
  ([#1504](https://github.com/fhempy/fhempy/pull/1504),
  [`abf431e`](https://github.com/fhempy/fhempy/commit/abf431ec94846e2c949fd4924c7f79b731989223))

- **doctor**: Suggest and change Zigbee2MQTT settings with one click
  ([#1506](https://github.com/fhempy/fhempy/pull/1506),
  [`add40c3`](https://github.com/fhempy/fhempy/commit/add40c373b912c8d693edce563b306c636f5bcd6))

- **fresh_ui**: Answers of the command line stand out and can be copied
  ([#1525](https://github.com/fhempy/fhempy/pull/1525),
  [`502dd13`](https://github.com/fhempy/fhempy/commit/502dd13bb732cb386240436eb8fa22cc454a7718))

- **tibber**: Right cheapest times, set cheapest_window, fewer events
  ([#1519](https://github.com/fhempy/fhempy/pull/1519),
  [`4c7d9bc`](https://github.com/fhempy/fhempy/commit/4c7d9bcd985eaff9a4efb68a9cd3f84cbc912966))

- **timeline**: New events appear without reloading the page
  ([#1511](https://github.com/fhempy/fhempy/pull/1511),
  [`6861651`](https://github.com/fhempy/fhempy/commit/68616517b5a1cb719c2ddb2625eeec376bab1f6f))

- **timeline**: Search the whole story ([#1510](https://github.com/fhempy/fhempy/pull/1510),
  [`3330eba`](https://github.com/fhempy/fhempy/commit/3330ebab15b09254048d7c8a8f6c6433155b3cb6))

- **timeline**: Summary of what happened when you come home
  ([#1513](https://github.com/fhempy/fhempy/pull/1513),
  [`9f3ef56`](https://github.com/fhempy/fhempy/commit/9f3ef5612bf69cdf85825925fbade16b9ec22191))

### Performance Improvements

- **fresh_ui**: Change the live devices without a new connection
  ([#1532](https://github.com/fhempy/fhempy/pull/1532),
  [`b6089c9`](https://github.com/fhempy/fhempy/commit/b6089c9b2a4a3c0d7f78cb10ece38bf857a2b97b))

- **fresh_ui, core**: Don't ask every FileLog for its set commands
  ([#1527](https://github.com/fhempy/fhempy/pull/1527),
  [`7d7d508`](https://github.com/fhempy/fhempy/commit/7d7d5085e0514103c9992bd4d83eeeeb20aeecbf))

- **habits**: 95 % less writes to the SD card or USB stick
  ([#1516](https://github.com/fhempy/fhempy/pull/1516),
  [`a380489`](https://github.com/fhempy/fhempy/commit/a38048956a7fe1e3866ec947a5c60ae89abc4b8c))

- **habits**: Learning no longer blocks fhempy ([#1517](https://github.com/fhempy/fhempy/pull/1517),
  [`48129b8`](https://github.com/fhempy/fhempy/commit/48129b846bd35327a0dc56ef3c8f187586fa36e5))

- **timeline**: Page doesn't wait 5 seconds for an answer which is ready
  ([#1512](https://github.com/fhempy/fhempy/pull/1512),
  [`a0751aa`](https://github.com/fhempy/fhempy/commit/a0751aa44fdb8573191959776047a590e7d774b5))

- **timeline**: Write much less to the disk ([#1515](https://github.com/fhempy/fhempy/pull/1515),
  [`7a1f0f2`](https://github.com/fhempy/fhempy/commit/7a1f0f2586f65f8988f2cefedf51aa512622c8b3))

### Testing

- **core**: Two tests don't fail on slow runners anymore
  ([#1514](https://github.com/fhempy/fhempy/pull/1514),
  [`39e0b78`](https://github.com/fhempy/fhempy/commit/39e0b780a10c98dde01f0dce6acfe3bec4db42e2))

- **doctor**: Test for Zigbee2MQTT settings doesn't fail on slow runners anymore
  ([#1524](https://github.com/fhempy/fhempy/pull/1524),
  [`1a48359`](https://github.com/fhempy/fhempy/commit/1a48359ca2bb1cbbdae45e65d281e29b5d6f6edb))


## v2.39.0 (2026-12-25)

### Bug Fixes

- **doctor**: Page stays in place when deleting
  ([#1488](https://github.com/fhempy/fhempy/pull/1488),
  [`44cefde`](https://github.com/fhempy/fhempy/commit/44cefdeac77d8d23ce88b44eb538cb123c1f816c))

- **scooter**: Don't take continuation chunks with header bytes as new frame
  ([#1494](https://github.com/fhempy/fhempy/pull/1494),
  [`74c7c72`](https://github.com/fhempy/fhempy/commit/74c7c72b2763b087a01e0a94a406463b84406813))

### Features

- **device_replace**: Replace a broken device, also by another manufacturer
  ([#1493](https://github.com/fhempy/fhempy/pull/1493),
  [`bccae49`](https://github.com/fhempy/fhempy/commit/bccae49874723e80c8acbb8f7bff9160c88273f4))

- **fresh_ui**: A tap on the indoor temperature shows its history
  ([#1487](https://github.com/fhempy/fhempy/pull/1487),
  [`4edbf0a`](https://github.com/fhempy/fhempy/commit/4edbf0a06144db0d3011217f16848af9294feff8))

- **homekit**: Find devices, readable readings and set commands per device type
  ([#1490](https://github.com/fhempy/fhempy/pull/1490),
  [`d7dc3cf`](https://github.com/fhempy/fhempy/commit/d7dc3cfc4cc0473b5b0151c652ed2a94716ca311))

- **house_ghost**: New smart home game House Ghost (Hausgeist)
  ([#1491](https://github.com/fhempy/fhempy/pull/1491),
  [`2c5333f`](https://github.com/fhempy/fhempy/commit/2c5333f1d939cc6d25b6150d0ba1d4f440001098))

- **mitemp, miflora**: Values from the shared Bluetooth scan instead of bluepy polling
  ([#1492](https://github.com/fhempy/fhempy/pull/1492),
  [`8095dd3`](https://github.com/fhempy/fhempy/commit/8095dd3f4c402c65570d6dc02c732e22de421684))

- **pyit600**: Additional reading "available" ([#1489](https://github.com/fhempy/fhempy/pull/1489),
  [`b104f21`](https://github.com/fhempy/fhempy/commit/b104f21af58293d90192168c957159ba76706ad3))

- **update_guard**: New module, checks after each update whether all devices still work
  ([#1495](https://github.com/fhempy/fhempy/pull/1495),
  [`131022b`](https://github.com/fhempy/fhempy/commit/131022b871d09f82f92fc9345c467f10c33ccf5a))


## v2.38.2 (2026-12-25)

### Bug Fixes

- **fresh_ui**: All devices shows changes live ([#1485](https://github.com/fhempy/fhempy/pull/1485),
  [`43cf17e`](https://github.com/fhempy/fhempy/commit/43cf17e94b2a3b78c5086fb36a5581713e27dd5f))

- **fresh_ui**: FHEMWEB no longer flashes up while a page loads
  ([#1486](https://github.com/fhempy/fhempy/pull/1486),
  [`e0ebe05`](https://github.com/fhempy/fhempy/commit/e0ebe05718dcad64eed3b5d0e489cd9270ec16b9))

- **tuya_cloud**: Retry loading a device and report refused commands
  ([#1481](https://github.com/fhempy/fhempy/pull/1481),
  [`53fff65`](https://github.com/fhempy/fhempy/commit/53fff650c43c8685e3abb6f6ded616af61f2c3ac))

### Features

- **doctor**: Find missing devices in automations, delete devices with missing references, notes
  first ([#1483](https://github.com/fhempy/fhempy/pull/1483),
  [`b00924c`](https://github.com/fhempy/fhempy/commit/b00924c47fd48ccd4c89a5a4319029b6a56db03f))

- **doctor**: Offer empty plots and FileLogs for deleting, warn when storage runs low
  ([#1484](https://github.com/fhempy/fhempy/pull/1484),
  [`fcac772`](https://github.com/fhempy/fhempy/commit/fcac772dcefb331c87e0101cb6ba66295a270564))

- **fresh_ui**: Delete several devices and show what still uses them
  ([#1482](https://github.com/fhempy/fhempy/pull/1482),
  [`dad3490`](https://github.com/fhempy/fhempy/commit/dad3490ba7134c2c2307fd39e9ace5254089d6c4))


## v2.38.1 (2026-12-24)

### Bug Fixes

- **dashboard**: Tablets only get the updates of what they show
  ([#1479](https://github.com/fhempy/fhempy/pull/1479),
  [`f05ffae`](https://github.com/fhempy/fhempy/commit/f05ffaec8536a01b16a465e0ae90b20d6fe91704))

- **fresh_ui**: No live values for a page nobody sees
  ([#1480](https://github.com/fhempy/fhempy/pull/1480),
  [`a17b6ed`](https://github.com/fhempy/fhempy/commit/a17b6edb386dbeb489c2dacef7023b26754e246c))

- **fresh_ui**: Open device page catches up on all readings after a lost connection
  ([#1478](https://github.com/fhempy/fhempy/pull/1478),
  [`dc41b89`](https://github.com/fhempy/fhempy/commit/dc41b898f0b27ad83c5f0ce0cb54cf45d58156d3))

- **fresh_ui**: Special characters stay right after the device list is read again
  ([#1477](https://github.com/fhempy/fhempy/pull/1477),
  [`fc34974`](https://github.com/fhempy/fhempy/commit/fc34974ab66dfe3a7733156b3dec7244083a691a))

- **system_monitor**: No averages over a few seconds, boot partition and missing mounts
  ([#1476](https://github.com/fhempy/fhempy/pull/1476),
  [`adf1a95`](https://github.com/fhempy/fhempy/commit/adf1a950de7b040b49f867bdc17fb040b1dc4ced))

### Documentation

- **system_monitor**: Measured CPU use compared with SYSMON
  ([#1475](https://github.com/fhempy/fhempy/pull/1475),
  [`d25d5a2`](https://github.com/fhempy/fhempy/commit/d25d5a20fc28fc134da4babafa63bc307d578c7b))


## v2.38.0 (2026-12-24)

### Features

- **system_monitor**: New module replaces SYSMON without forking FHEM, doctor offers the switch
  ([#1474](https://github.com/fhempy/fhempy/pull/1474),
  [`a691856`](https://github.com/fhempy/fhempy/commit/a69185671bdb3b79a8e13471484a234830fa4d21))


## v2.37.2 (2026-12-24)

### Bug Fixes

- **fresh_ui**: Smaller bar at the bottom of the phone that never moves
  ([#1473](https://github.com/fhempy/fhempy/pull/1473),
  [`443e512`](https://github.com/fhempy/fhempy/commit/443e512fc700bee48808fcdd7d6f72dfa95693eb))


## v2.37.1 (2026-12-24)

### Bug Fixes

- **appliance_monitor**: No nightly optimization without new programs
  ([#1469](https://github.com/fhempy/fhempy/pull/1469),
  [`273e953`](https://github.com/fhempy/fhempy/commit/273e9534e4c92c80d1cd37abe0940952f031cac6))

- **arp_presence**: Read the neighbour table only after probes and changes
  ([#1464](https://github.com/fhempy/fhempy/pull/1464),
  [`9c6531d`](https://github.com/fhempy/fhempy/commit/9c6531d43e3a35414d30e05466d20460058a0ba4))

- **fresh_ui**: Long commands run as a whole, no error dialog on device pages
  ([#1463](https://github.com/fhempy/fhempy/pull/1463),
  [`073f025`](https://github.com/fhempy/fhempy/commit/073f02565df0a67e00528a51596f6a26f2ff57dd))

- **googlecast**: One shared cast discovery, speakers polled every 5 minutes
  ([#1468](https://github.com/fhempy/fhempy/pull/1468),
  [`2145676`](https://github.com/fhempy/fhempy/commit/2145676f0848f5ca642b123c696ca703010a9ebe))

- **nespresso_ble**: Gatttool reader without polling twice a second
  ([#1467](https://github.com/fhempy/fhempy/pull/1467),
  [`d529bf1`](https://github.com/fhempy/fhempy/commit/d529bf113d9eab5e198124555c40d1ef97f09338))

- **search**: Send the devices reading only when the count changes
  ([#1471](https://github.com/fhempy/fhempy/pull/1471),
  [`cc7c716`](https://github.com/fhempy/fhempy/commit/cc7c716d05c541f582987053ced4ff4f558a0acf))

### Build System

- **ci**: Ignore PyGObject > 3.50 and paho-mqtt 2 in Dependabot
  ([#1460](https://github.com/fhempy/fhempy/pull/1460),
  [`1863ee5`](https://github.com/fhempy/fhempy/commit/1863ee5c3e130c4f4abc3a1a1a8dd87da60cfeff))

### Documentation

- **readme**: Fresh UI is fast, lightweight and full of features
  ([#1472](https://github.com/fhempy/fhempy/pull/1472),
  [`2a06160`](https://github.com/fhempy/fhempy/commit/2a06160a7523afa1d14a69e33c480ced82bf2af9))

### Features

- **doctor**: Suggest switching PRESENCE ping/bluetooth to fhempy to save CPU
  ([#1465](https://github.com/fhempy/fhempy/pull/1465),
  [`87628f1`](https://github.com/fhempy/fhempy/commit/87628f199d74d545234c165e50cea539d71930d9))

- **fresh_ui**: Command line for long commands and whole lists
  ([#1466](https://github.com/fhempy/fhempy/pull/1466),
  [`c2862bb`](https://github.com/fhempy/fhempy/commit/c2862bb3a8945dc85524c2ed38486bb73e7c8601))

- **fresh_ui**: Wider command line with times on the log page
  ([#1470](https://github.com/fhempy/fhempy/pull/1470),
  [`2be6c42`](https://github.com/fhempy/fhempy/commit/2be6c4237841107aeabfc888d7e9d243d60b64f2))


## v2.37.0 (2026-12-24)

### Bug Fixes

- **ci**: Keep typing-extensions in tests.txt for tox 4.71.1
  ([#1458](https://github.com/fhempy/fhempy/pull/1458),
  [`5a874d1`](https://github.com/fhempy/fhempy/commit/5a874d1b54236bee5579cf2c18fb7a6172c456a5))

- **doif_editor**: Empty command block () is valid, DOELSE () can be saved
  ([#1452](https://github.com/fhempy/fhempy/pull/1452),
  [`17bb86c`](https://github.com/fhempy/fhempy/commit/17bb86ceac04f911a9d620aa7a43662691fc6d6e))

- **doif_editor**: Empty command block () is valid, DOELSE () can be saved
  ([#1451](https://github.com/fhempy/fhempy/pull/1451),
  [`50c124b`](https://github.com/fhempy/fhempy/commit/50c124b026c23827fcd4bcfa57d3bc47ef128784))

- **doif_editor**: Empty command block () is valid, DOELSE () can be saved
  ([#1450](https://github.com/fhempy/fhempy/pull/1450),
  [`df1d99e`](https://github.com/fhempy/fhempy/commit/df1d99e0e5bc8c40340d5ad9c47cae366327be11))

- **doif_editor**: Empty command block () is valid, DOELSE () can be saved
  ([#1448](https://github.com/fhempy/fhempy/pull/1448),
  [`3c56076`](https://github.com/fhempy/fhempy/commit/3c560769fb82d8450a3ce07546d2fffbffac09f3))

- **doif_editor**: Empty command block () is valid, DOELSE () can be saved
  ([#1449](https://github.com/fhempy/fhempy/pull/1449),
  [`0e039f8`](https://github.com/fhempy/fhempy/commit/0e039f80b546b83b64310a92b22ad89a6f7309e5))

- **doif_editor**: Empty command block () is valid, DOELSE () can be saved
  ([#1446](https://github.com/fhempy/fhempy/pull/1446),
  [`1be6702`](https://github.com/fhempy/fhempy/commit/1be67022cde538de8ef86992e3b7ac7ed0a1231d))

- **spotify_connect_player**: Update manifest/lock for playwright-1.66.1
  ([#1453](https://github.com/fhempy/fhempy/pull/1453),
  [`34f24da`](https://github.com/fhempy/fhempy/commit/34f24daa8af29467f994986631a66db32a0488b8))

- **spotify_connect_player**: Update playwright to 1.66.1
  ([#1453](https://github.com/fhempy/fhempy/pull/1453),
  [`34f24da`](https://github.com/fhempy/fhempy/commit/34f24daa8af29467f994986631a66db32a0488b8))

- **tuya**: Update manifest/lock for tinytuya-1.22.0
  ([#1454](https://github.com/fhempy/fhempy/pull/1454),
  [`ffffe6c`](https://github.com/fhempy/fhempy/commit/ffffe6c9910585a4c0b3934635a9e548ffd220a8))

- **tuya**: Update tinytuya to 1.22.0 ([#1454](https://github.com/fhempy/fhempy/pull/1454),
  [`ffffe6c`](https://github.com/fhempy/fhempy/commit/ffffe6c9910585a4c0b3934635a9e548ffd220a8))

### Build System

- **ci**: Ignore slixmpp >= 1.9 in Dependabot ([#1445](https://github.com/fhempy/fhempy/pull/1445),
  [`0396417`](https://github.com/fhempy/fhempy/commit/0396417e00d1e23ffdb9a2c89e6bfb81a77270c5))

- **ci**: Update tox to 4.71.1 in CI requirements
  ([#1458](https://github.com/fhempy/fhempy/pull/1458),
  [`5a874d1`](https://github.com/fhempy/fhempy/commit/5a874d1b54236bee5579cf2c18fb7a6172c456a5))

- **deps**: Bump tox from 4.69.1 to 4.71.1 in /.github/requirements
  ([#1458](https://github.com/fhempy/fhempy/pull/1458),
  [`5a874d1`](https://github.com/fhempy/fhempy/commit/5a874d1b54236bee5579cf2c18fb7a6172c456a5))

- **deps**: Update pytest-env to 1.11.2 ([#1414](https://github.com/fhempy/fhempy/pull/1414),
  [`ccbc39a`](https://github.com/fhempy/fhempy/commit/ccbc39a474a8b32afc2a27117571894cf25e9764))

- **deps**: Update pyyaml to 6.0.5 ([#1410](https://github.com/fhempy/fhempy/pull/1410),
  [`a63953b`](https://github.com/fhempy/fhempy/commit/a63953b68394c3f4bf365242b5a0e15b6ca1a5c7))

- **deps**: Update tox to 4.71.0 ([#1413](https://github.com/fhempy/fhempy/pull/1413),
  [`9f3377b`](https://github.com/fhempy/fhempy/commit/9f3377ba99cd38473bcf9361f79a3e607671b30d))

- **deps**: Update tox to 4.71.1 ([#1457](https://github.com/fhempy/fhempy/pull/1457),
  [`3462c04`](https://github.com/fhempy/fhempy/commit/3462c0442027f93d9bbeb39ee0fd255ffda4ac98))

- **deps**: Update uv to 0.14.0 ([#1412](https://github.com/fhempy/fhempy/pull/1412),
  [`32df9fe`](https://github.com/fhempy/fhempy/commit/32df9fe5c569330c531e1a48dc227590c0d7c682))

- **deps-dev**: Bump playwright from 1.66.0 to 1.66.1
  ([#1453](https://github.com/fhempy/fhempy/pull/1453),
  [`34f24da`](https://github.com/fhempy/fhempy/commit/34f24daa8af29467f994986631a66db32a0488b8))

- **deps-dev**: Bump tinytuya from 1.21.2 to 1.22.0
  ([#1454](https://github.com/fhempy/fhempy/pull/1454),
  [`ffffe6c`](https://github.com/fhempy/fhempy/commit/ffffe6c9910585a4c0b3934635a9e548ffd220a8))

### Documentation

- **readme**: Recommended modules for newcomers
  ([#1459](https://github.com/fhempy/fhempy/pull/1459),
  [`b8b38e2`](https://github.com/fhempy/fhempy/commit/b8b38e20e3a5ad096d25367f55759da3bf52a618))

- **readme**: Restructure README for newcomers ([#1447](https://github.com/fhempy/fhempy/pull/1447),
  [`0285b3d`](https://github.com/fhempy/fhempy/commit/0285b3dddf8fcac2a19e8fda59458096634a8b81))

### Features

- **appliance_monitor**: New module learns washer, dryer and dishwasher programs
  ([#1444](https://github.com/fhempy/fhempy/pull/1444),
  [`379786b`](https://github.com/fhempy/fhempy/commit/379786b8e1251d08ae465283c48d993c143426f5))

- **doif_editor**: One click 'else: the opposite'
  ([#1449](https://github.com/fhempy/fhempy/pull/1449),
  [`0e039f8`](https://github.com/fhempy/fhempy/commit/0e039f80b546b83b64310a92b22ad89a6f7309e5))

- **doif_editor**: Own templates ([#1451](https://github.com/fhempy/fhempy/pull/1451),
  [`50c124b`](https://github.com/fhempy/fhempy/commit/50c124b026c23827fcd4bcfa57d3bc47ef128784))

- **doif_editor**: Run-on block (on, off after a time without new trigger)
  ([#1448](https://github.com/fhempy/fhempy/pull/1448),
  [`3c56076`](https://github.com/fhempy/fhempy/commit/3c560769fb82d8450a3ce07546d2fffbffac09f3))

- **doif_editor**: Use an automation for other devices
  ([#1450](https://github.com/fhempy/fhempy/pull/1450),
  [`df1d99e`](https://github.com/fhempy/fhempy/commit/df1d99e0e5bc8c40340d5ad9c47cae366327be11))

- **doif_editor**: What if test values ([#1452](https://github.com/fhempy/fhempy/pull/1452),
  [`17bb86c`](https://github.com/fhempy/fhempy/commit/17bb86ceac04f911a9d620aa7a43662691fc6d6e))

- **fresh_ui**: Charts on the whole screen, with zoom and comparison
  ([#1442](https://github.com/fhempy/fhempy/pull/1442),
  [`62c2057`](https://github.com/fhempy/fhempy/commit/62c205718d924eaaa085d77c9f2898e73150aa96))

- **ventilation**: Ventilation hints and open window warnings
  ([#1443](https://github.com/fhempy/fhempy/pull/1443),
  [`f91edab`](https://github.com/fhempy/fhempy/commit/f91edabf3042403a7a5fcaa446ecfeb4d9e27a26))

### Refactoring

- **doif_editor**: What if actions next to the other selection actions
  ([#1452](https://github.com/fhempy/fhempy/pull/1452),
  [`17bb86c`](https://github.com/fhempy/fhempy/commit/17bb86ceac04f911a9d620aa7a43662691fc6d6e))

- **doif_editor**: What if result text without nested ternary
  ([#1452](https://github.com/fhempy/fhempy/pull/1452),
  [`17bb86c`](https://github.com/fhempy/fhempy/commit/17bb86ceac04f911a9d620aa7a43662691fc6d6e))


## v2.36.7 (2026-12-24)

### Bug Fixes

- **fresh_ui**: One type scale and the same structure on all pages
  ([#1438](https://github.com/fhempy/fhempy/pull/1438),
  [`81ed9b5`](https://github.com/fhempy/fhempy/commit/81ed9b5902e9870c69839d6cae2d06038fdfbfb6))

### Features

- **fresh_ui**: Change several devices at once ([#1439](https://github.com/fhempy/fhempy/pull/1439),
  [`515e4f5`](https://github.com/fhempy/fhempy/commit/515e4f566689c4089e81a3fcd3e84f5b8982cf96))

- **fresh_ui**: History of definitions and attributes with undo
  ([#1441](https://github.com/fhempy/fhempy/pull/1441),
  [`463f339`](https://github.com/fhempy/fhempy/commit/463f3393c986f9c46118a00739e130d8f10c2ed7))

- **fresh_ui**: Why did a device switch ([#1440](https://github.com/fhempy/fhempy/pull/1440),
  [`7d8e0fe`](https://github.com/fhempy/fhempy/commit/7d8e0fe227eccec7f0d50832695d880b90532ce5))


## v2.36.6 (2026-12-23)

### Bug Fixes

- **fresh_ui**: FileLog as a normal row, readings with HTML are rendered
  ([#1437](https://github.com/fhempy/fhempy/pull/1437),
  [`699b24e`](https://github.com/fhempy/fhempy/commit/699b24e9206235cfd0183f571a18057fd484eddc))

### Features

- **fresh_ui**: Sensor for the temperature of the start page, outdoor temperature
  ([#1436](https://github.com/fhempy/fhempy/pull/1436),
  [`00b704e`](https://github.com/fhempy/fhempy/commit/00b704e91039e9625cd90ee9219fda7df6e1b451))


## v2.36.5 (2026-12-23)

### Bug Fixes

- **fresh_ui**: Disabled devices count nowhere ([#1434](https://github.com/fhempy/fhempy/pull/1434),
  [`3973bab`](https://github.com/fhempy/fhempy/commit/3973babc2878286772ff8564facb08dac068067b))

### Performance Improvements

- **fresh_ui**: First visit, long lists and device pages much faster
  ([#1435](https://github.com/fhempy/fhempy/pull/1435),
  [`73e041b`](https://github.com/fhempy/fhempy/commit/73e041bfad9282bded48d11383d6e7d0ddc0debb))


## v2.36.4 (2026-12-23)

### Bug Fixes

- **fresh_ui**: Device page fits the phone screen, clearer list of attributes
  ([#1431](https://github.com/fhempy/fhempy/pull/1431),
  [`1085c0b`](https://github.com/fhempy/fhempy/commit/1085c0bc4b89a43328f281b4aed1a6f99f1ec5a9))

### Features

- **fresh_ui**: Curves of all readings from the timeline, record the history of a reading
  ([#1433](https://github.com/fhempy/fhempy/pull/1433),
  [`ee16c3c`](https://github.com/fhempy/fhempy/commit/ee16c3c9afc472f198fa3803f16077876543982b))

- **fresh_ui**: Ignore every problem in "Needs you", leave sensors out of the room temperature
  ([#1432](https://github.com/fhempy/fhempy/pull/1432),
  [`b368d6d`](https://github.com/fhempy/fhempy/commit/b368d6dcb9b31fa9f227bbcb13997358039da86b))


## v2.36.3 (2026-12-23)

### Bug Fixes

- **core**: Set/get values with = are no longer named arguments
  ([#1428](https://github.com/fhempy/fhempy/pull/1428),
  [`70a192b`](https://github.com/fhempy/fhempy/commit/70a192b2117c908b3022b2abcdb7184893453d6f))

- **fresh_ui**: Open search results again, recognize cur_power as watts, keep slider value visible
  ([#1426](https://github.com/fhempy/fhempy/pull/1426),
  [`904acb0`](https://github.com/fhempy/fhempy/commit/904acb0b7060ee5c932e04aa40f8d5155c54027d))

### Features

- **fresh_ui**: FHEM icons in the style of Material Design 3
  ([#1430](https://github.com/fhempy/fhempy/pull/1430),
  [`a03adec`](https://github.com/fhempy/fhempy/commit/a03adec0172d3f8265114289248594afcdcf82d7))

- **fresh_ui**: Ignore unreachable devices, open the devices behind the numbers
  ([#1427](https://github.com/fhempy/fhempy/pull/1427),
  [`d7ea4ee`](https://github.com/fhempy/fhempy/commit/d7ea4ee4954694d2dfacb303e1a8cc1c4e2bb3cb))

- **fresh_ui**: Pages open faster, room filter, double-click edits, menu of a reading
  ([#1429](https://github.com/fhempy/fhempy/pull/1429),
  [`eb1dd09`](https://github.com/fhempy/fhempy/commit/eb1dd09172927c06339389a1e2c5df2c7937fa75))


## v2.36.2 (2026-12-22)

### Features

- **fresh_ui**: Attribute editor with syntax highlighting and live preview of devStateIcon
  ([#1425](https://github.com/fhempy/fhempy/pull/1425),
  [`13f9d4f`](https://github.com/fhempy/fhempy/commit/13f9d4f517dc66fb8e978b069ce4366e048dbfd4))


## v2.36.1 (2026-12-22)

### Bug Fixes

- **fresh_ui**: Don't show the state twice in a row
  ([#1423](https://github.com/fhempy/fhempy/pull/1423),
  [`8719d9c`](https://github.com/fhempy/fhempy/commit/8719d9c134876fccf48dde0fef6e0a3915e79810))

- **fresh_ui**: Show devStateIcon in favorites right away
  ([#1421](https://github.com/fhempy/fhempy/pull/1421),
  [`1903377`](https://github.com/fhempy/fhempy/commit/1903377a842b84cea7cdf05273a7a81d8d6502f3))

- **fresh_ui**: Show the state only once, with stateFormat only its text
  ([#1424](https://github.com/fhempy/fhempy/pull/1424),
  [`6ee8d6e`](https://github.com/fhempy/fhempy/commit/6ee8d6e3d8b8a385c7ff6087a7f4d4464308f594))

### Features

- **core**: Staged start also waits while FHEM itself is busy
  ([#1422](https://github.com/fhempy/fhempy/pull/1422),
  [`714cd2e`](https://github.com/fhempy/fhempy/commit/714cd2e7c6d8e9fa8ce59e8325548be0fac19df0))


## v2.36.0 (2026-12-22)

### Bug Fixes

- **core**: Ask BindingsIo for its protocol again, readable no-answer logs
  ([#1418](https://github.com/fhempy/fhempy/pull/1418),
  [`2eadde5`](https://github.com/fhempy/fhempy/commit/2eadde5ceb933f50ffa3ed6d677738660cff9bc8))

### Features

- **esphome_device**: ESPHome devices directly in FHEM without MQTT
  ([#1406](https://github.com/fhempy/fhempy/pull/1406),
  [`4007da0`](https://github.com/fhempy/fhempy/commit/4007da067c2e2542a7ca69be4deec686be16678b))

- **fresh_ui**: Clearer control, easier attributes, module help and module pages
  ([#1419](https://github.com/fhempy/fhempy/pull/1419),
  [`536a7f8`](https://github.com/fhempy/fhempy/commit/536a7f83f347019e82adb598140adaf1f2fa05a0))


## v2.35.2 (2026-12-22)

### Bug Fixes

- **oralb**: No empty last session, versions don't alternate, modes keep off
  ([#1408](https://github.com/fhempy/fhempy/pull/1408),
  [`410df11`](https://github.com/fhempy/fhempy/commit/410df1131b6605cf068a83a6a4b2332d4da844b3))

- **oralb**: Sessions_today counts sessions fhempy didn't receive
  ([#1416](https://github.com/fhempy/fhempy/pull/1416),
  [`9e95978`](https://github.com/fhempy/fhempy/commit/9e959780a1c41e05ef814ae6e53c8192d4d7f480))

- **oralb**: Settings stuck while the brush shows state 9, report weak signal
  ([#1407](https://github.com/fhempy/fhempy/pull/1407),
  [`a4ef3f0`](https://github.com/fhempy/fhempy/commit/a4ef3f05b65e05db4a8afd032e49ef0a97ffabc4))

### Features

- **fresh_ui**: Material Design 3 with any accent colour
  ([#1415](https://github.com/fhempy/fhempy/pull/1415),
  [`4485cf8`](https://github.com/fhempy/fhempy/commit/4485cf8b9a0de2039effa48a716f55b1de961feb))

- **fresh_ui**: Quick view, own plots and clearer pages
  ([#1409](https://github.com/fhempy/fhempy/pull/1409),
  [`b745248`](https://github.com/fhempy/fhempy/commit/b745248de0d863d0c54d47e4e7265353e3c92278))


## v2.35.1 (2026-12-21)

### Bug Fixes

- **ble_monitor**: Update janus to 2.1.1 ([#1398](https://github.com/fhempy/fhempy/pull/1398),
  [`8a465e9`](https://github.com/fhempy/fhempy/commit/8a465e90bfa11f0de8c6a1f5344c5300c78b6f7a))

- **ci**: Keep typing-extensions in tests.txt for tox 4.69.1
  ([#1377](https://github.com/fhempy/fhempy/pull/1377),
  [`41c801a`](https://github.com/fhempy/fhempy/commit/41c801a670ca11ec4503fdea117ed01d0182a003))

- **doif_editor**: Rename rules and keep title changes on Ctrl+S
  ([#1403](https://github.com/fhempy/fhempy/pull/1403),
  [`eebb5fa`](https://github.com/fhempy/fhempy/commit/eebb5fa6a130bf6646e86cf6de98d512710bbb52))

- **esphome_ble_proxy**: Update Bluetooth stack (habluetooth 10, bleak 3.1)
  ([#1399](https://github.com/fhempy/fhempy/pull/1399),
  [`6ef79e9`](https://github.com/fhempy/fhempy/commit/6ef79e98b04e1471984ef74336cf745994c091ec))

- **googlecast**: Update yt-dlp to 2026.12.12 ([#1400](https://github.com/fhempy/fhempy/pull/1400),
  [`d6823a5`](https://github.com/fhempy/fhempy/commit/d6823a5981bda3a0452722a1b9d66281eecc43c9))

- **gree_climate**: Update greeclimate to 4.3.7
  ([#1396](https://github.com/fhempy/fhempy/pull/1396),
  [`95fd424`](https://github.com/fhempy/fhempy/commit/95fd42478ea47c4c1fa2d2e2e3c16e495874e8ff))

- **object_detection**: Update ai-edge-litert to 2.5.0
  ([#1402](https://github.com/fhempy/fhempy/pull/1402),
  [`4a0d2bd`](https://github.com/fhempy/fhempy/commit/4a0d2bd94272ab706efff1acc338da8d9deb796d))

- **peer_installer**: Update asyncssh to 2.25.0
  ([#1397](https://github.com/fhempy/fhempy/pull/1397),
  [`2b13b99`](https://github.com/fhempy/fhempy/commit/2b13b990c0ccf4a0189dc55fc4c21dd705c11df3))

- **prusalink**: Update httpx to 0.29.0 ([#1165](https://github.com/fhempy/fhempy/pull/1165),
  [`979ec1a`](https://github.com/fhempy/fhempy/commit/979ec1a72e540d86696e7b94eb273c7ea58f7aa0))

- **prusalink**: Update manifest/lock for httpx-0.29.0
  ([#1165](https://github.com/fhempy/fhempy/pull/1165),
  [`979ec1a`](https://github.com/fhempy/fhempy/commit/979ec1a72e540d86696e7b94eb273c7ea58f7aa0))

- **spotify_connect_player**: Update manifest/lock for playwright-1.66.0
  ([#1343](https://github.com/fhempy/fhempy/pull/1343),
  [`ef542d4`](https://github.com/fhempy/fhempy/commit/ef542d4257e9f2b1535d997a3278eb764b76d912))

- **spotify_connect_player**: Update playwright to 1.66.0
  ([#1343](https://github.com/fhempy/fhempy/pull/1343),
  [`ef542d4`](https://github.com/fhempy/fhempy/commit/ef542d4257e9f2b1535d997a3278eb764b76d912))

- **tuya**: Update manifest for tinytuya 1.21.2
  ([#1304](https://github.com/fhempy/fhempy/pull/1304),
  [`2cfde34`](https://github.com/fhempy/fhempy/commit/2cfde343adf9a3f219a33790a8215bd3250de965))

- **tuya**: Update tinytuya to 1.21.2 ([#1304](https://github.com/fhempy/fhempy/pull/1304),
  [`2cfde34`](https://github.com/fhempy/fhempy/commit/2cfde343adf9a3f219a33790a8215bd3250de965))

- **volvo**: Update volvocarsapi to 0.7.0 ([#1401](https://github.com/fhempy/fhempy/pull/1401),
  [`6a8461d`](https://github.com/fhempy/fhempy/commit/6a8461dd22e482b08b98897ebb377a075bf2b09a))

### Build System

- **ci**: Update actions-setup-perl to 1.44.6 ([#1303](https://github.com/fhempy/fhempy/pull/1303),
  [`672f1e3`](https://github.com/fhempy/fhempy/commit/672f1e30b49abf71783721602171eae70e0a0214))

- **ci**: Update tox to 4.69.1 in CI requirements
  ([#1377](https://github.com/fhempy/fhempy/pull/1377),
  [`41c801a`](https://github.com/fhempy/fhempy/commit/41c801a670ca11ec4503fdea117ed01d0182a003))

- **deps**: Bump tox from 4.67.17 to 4.69.1 in /.github/requirements
  ([#1377](https://github.com/fhempy/fhempy/pull/1377),
  [`41c801a`](https://github.com/fhempy/fhempy/commit/41c801a670ca11ec4503fdea117ed01d0182a003))

- **deps**: Update pyyaml to 6.0.4 ([#1341](https://github.com/fhempy/fhempy/pull/1341),
  [`403ca36`](https://github.com/fhempy/fhempy/commit/403ca36eced0b5927cb7a2bca6048edda4cbcdc0))

- **deps**: Update tox to 4.68.4 ([#1342](https://github.com/fhempy/fhempy/pull/1342),
  [`91a4e6e`](https://github.com/fhempy/fhempy/commit/91a4e6e8d3e11eac200128bd67f4e7ba20ea69d5))

- **deps-dev**: Bump httpx from 0.28.1 to 0.29.0
  ([#1165](https://github.com/fhempy/fhempy/pull/1165),
  [`979ec1a`](https://github.com/fhempy/fhempy/commit/979ec1a72e540d86696e7b94eb273c7ea58f7aa0))

- **deps-dev**: Bump playwright from 1.65.2 to 1.66.0
  ([#1343](https://github.com/fhempy/fhempy/pull/1343),
  [`ef542d4`](https://github.com/fhempy/fhempy/commit/ef542d4257e9f2b1535d997a3278eb764b76d912))

- **deps-dev**: Bump tinytuya from 1.21.1 to 1.21.2
  ([#1304](https://github.com/fhempy/fhempy/pull/1304),
  [`2cfde34`](https://github.com/fhempy/fhempy/commit/2cfde343adf9a3f219a33790a8215bd3250de965))

### Features

- **fresh_ui**: Rooms at a glance, pages without reload, confirmed commands
  ([#1404](https://github.com/fhempy/fhempy/pull/1404),
  [`1f14325`](https://github.com/fhempy/fhempy/commit/1f1432579a12781031700a1e1e94e0fcb430dcb5))

- **matter**: ResetEnergy sets the energy reading to 0
  ([#1405](https://github.com/fhempy/fhempy/pull/1405),
  [`fc4d403`](https://github.com/fhempy/fhempy/commit/fc4d4034fa539abbf1d26978b7cbac0b8173932c))


## v2.35.0 (2026-12-21)

### Features

- **oralb**: New module for Oral-B Bluetooth toothbrushes
  ([#1395](https://github.com/fhempy/fhempy/pull/1395),
  [`6ded801`](https://github.com/fhempy/fhempy/commit/6ded8016b9759fe689b987bba8913e6c38931ee7))


## v2.34.4 (2026-12-20)

### Bug Fixes

- **core**: Valid Perl when no FHEM module file changed
  ([#1390](https://github.com/fhempy/fhempy/pull/1390),
  [`a7a945f`](https://github.com/fhempy/fhempy/commit/a7a945f22465ecab7150aed9b5abbe84fbbb306c))

- **fresh_ui**: Rooms on start page with touchpad style, all rooms when none is real
  ([#1392](https://github.com/fhempy/fhempy/pull/1392),
  [`4657779`](https://github.com/fhempy/fhempy/commit/46577799441bfd8e3c24bc64e92f199fcc1d27bf))

- **matter**: Failed matter_refresh sets lastError instead of task error
  ([#1391](https://github.com/fhempy/fhempy/pull/1391),
  [`ba63006`](https://github.com/fhempy/fhempy/commit/ba63006ecec22486a6f983b957de9497399cc86e))


## v2.34.3 (2026-12-19)

### Bug Fixes

- **fresh_ui**: Rooms missing on start page and sidebar with extension links in the menu
  ([#1387](https://github.com/fhempy/fhempy/pull/1387),
  [`84350dc`](https://github.com/fhempy/fhempy/commit/84350dcd29d874cbd9592486750eda568bd40271))


## v2.34.2 (2026-12-19)

### Bug Fixes

- **fresh_ui**: DevStateIcon commands on cards and device page, one font in all tabs, no stale
  stylesheet ([#1386](https://github.com/fhempy/fhempy/pull/1386),
  [`031cb7f`](https://github.com/fhempy/fhempy/commit/031cb7f008dee506fe489c2050f1e9ef86304e2b))


## v2.34.1 (2026-12-19)

### Bug Fixes

- **fresh_ui**: Device page, plots, room names, arrange and save preview
  ([#1385](https://github.com/fhempy/fhempy/pull/1385),
  [`50cab50`](https://github.com/fhempy/fhempy/commit/50cab504fd6fb19297f663313737b79dcd748236))


## v2.34.0 (2026-12-19)

### Bug Fixes

- **openwrt**: Parallel state saves no longer fail
  ([#1383](https://github.com/fhempy/fhempy/pull/1383),
  [`b8a5e8b`](https://github.com/fhempy/fhempy/commit/b8a5e8b37f5592f119a349f5447120e0df13b929))

### Features

- **fhemweb_theme**: Modern look for FHEMWEB ([#1382](https://github.com/fhempy/fhempy/pull/1382),
  [`b661bc5`](https://github.com/fhempy/fhempy/commit/b661bc5defe70053b562dfecd442026203ad6b47))

- **fresh_ui**: Rename fhemweb_theme to fresh_ui, fixes from a full click test
  ([#1384](https://github.com/fhempy/fhempy/pull/1384),
  [`97abdcf`](https://github.com/fhempy/fhempy/commit/97abdcf23820975a38e0a435194242c47207d114))

- **openwrt**: Move traffic rules and show them as a table
  ([#1381](https://github.com/fhempy/fhempy/pull/1381),
  [`c67c0ba`](https://github.com/fhempy/fhempy/commit/c67c0ba4cdb8dcf54d9397e076145531b8aa572f))


## v2.33.2 (2026-12-18)

### Bug Fixes

- **openwrt**: Ad blocker on/off as LuCI and GL.iNet show it, full-width card
  ([#1378](https://github.com/fhempy/fhempy/pull/1378),
  [`0c63298`](https://github.com/fhempy/fhempy/commit/0c632981c2893204d7ea4bdd5e3aa1f6ac0087b5))

- **openwrt**: SonarCloud findings (password literal, regexes, IP literals, complexity)
  ([#1380](https://github.com/fhempy/fhempy/pull/1380),
  [`d1c18b8`](https://github.com/fhempy/fhempy/commit/d1c18b85740eead3ee639153ef4340d66b587675))

### Features

- **netzburgenland_smartmeter**: Energy chart with day/week/month/year views
  ([#1379](https://github.com/fhempy/fhempy/pull/1379),
  [`49e810f`](https://github.com/fhempy/fhempy/commit/49e810f2816861ccc4b9b87b573efc882a36f73e))


## v2.33.1 (2026-12-18)

### Features

- **openwrt**: Back up the router settings into FHEM and restore them
  ([#1371](https://github.com/fhempy/fhempy/pull/1371),
  [`91c768a`](https://github.com/fhempy/fhempy/commit/91c768ad18804950f25dc12545f069a1b4c325be))

- **openwrt**: Data usage per device today and this month
  ([#1367](https://github.com/fhempy/fhempy/pull/1367),
  [`2c5fb25`](https://github.com/fhempy/fhempy/commit/2c5fb253b38582cb10c0726e6a9c43fae7eefdc0))

- **openwrt**: Package and firmware updates of the router
  ([#1370](https://github.com/fhempy/fhempy/pull/1370),
  [`4e19f4c`](https://github.com/fhempy/fhempy/commit/4e19f4c0b496f1a7921a3ba534c2e5aa35785b70))

- **openwrt**: Pause the internet of a device and block it at times
  ([#1366](https://github.com/fhempy/fhempy/pull/1366),
  [`fde64f4`](https://github.com/fhempy/fhempy/commit/fde64f4215711a5a7c7c2675c15599d29986b42d))

- **openwrt**: Planned restarts and internet connection readings
  ([#1372](https://github.com/fhempy/fhempy/pull/1372),
  [`89eef3b`](https://github.com/fhempy/fhempy/commit/89eef3bc8c52e97b1849fd8a423940a7ce2a0b4f))

- **openwrt**: Show only available functions, missing packages in one card, Security tab
  ([#1376](https://github.com/fhempy/fhempy/pull/1376),
  [`c1c6c9f`](https://github.com/fhempy/fhempy/commit/c1c6c9f9ec8b3c0bd93d584a65e73f6bab962830))

- **openwrt**: Show, switch and add dynamic DNS names
  ([#1369](https://github.com/fhempy/fhempy/pull/1369),
  [`4624597`](https://github.com/fhempy/fhempy/commit/462459773374c1c1afc6603ca157cc28b90479ae))

- **openwrt**: Show, switch and add traffic rules
  ([#1365](https://github.com/fhempy/fhempy/pull/1365),
  [`2af5637`](https://github.com/fhempy/fhempy/commit/2af5637eff615a05f06f136d7bba3fee73f331f1))

- **openwrt**: Smart queue management (SQM) against lag
  ([#1373](https://github.com/fhempy/fhempy/pull/1373),
  [`9127be3`](https://github.com/fhempy/fhempy/commit/9127be320f5f4ea641a3c14750c2c34d9bfea164))

- **openwrt**: Switch the ad blocker of the router and show its numbers
  ([#1368](https://github.com/fhempy/fhempy/pull/1368),
  [`e95ec4d`](https://github.com/fhempy/fhempy/commit/e95ec4d513d6110a7eeac42916c7c1907c3cd85e))

- **openwrt**: Times for the normal Wi-Fi ([#1375](https://github.com/fhempy/fhempy/pull/1375),
  [`30c8fd4`](https://github.com/fhempy/fhempy/commit/30c8fd411d76435268cc6ebe362829c62171111e))

- **openwrt**: Wake devices of the network with Wake-on-LAN
  ([#1374](https://github.com/fhempy/fhempy/pull/1374),
  [`7e75e23`](https://github.com/fhempy/fhempy/commit/7e75e23a8e72bf9e5f3f023c94f2485d8bb5bf09))


## v2.33.0 (2026-12-17)

### Features

- **netzburgenland_smartmeter**: New module for the Netz Burgenland smart meter
  ([#1364](https://github.com/fhempy/fhempy/pull/1364),
  [`4d2f86f`](https://github.com/fhempy/fhempy/commit/4d2f86fcdc95e3180ec3eae385aebae5dfa2c627))


## v2.32.5 (2026-12-17)

### Bug Fixes

- **timeline**: Events are recorded again ([#1362](https://github.com/fhempy/fhempy/pull/1362),
  [`f3b5c8a`](https://github.com/fhempy/fhempy/commit/f3b5c8a16d8d0b0670883bcbca89e8048c4cb80b))

### Features

- **openwrt**: Device page in areas (tabs) ([#1359](https://github.com/fhempy/fhempy/pull/1359),
  [`e158b8c`](https://github.com/fhempy/fhempy/commit/e158b8cbb6c39d3435fb344bbbf33039d0a33297))

- **openwrt**: Open LuCI and SSH on the WAN side for chosen addresses
  ([#1360](https://github.com/fhempy/fhempy/pull/1360),
  [`9b330ad`](https://github.com/fhempy/fhempy/commit/9b330adcdc9840f44dc590192c05520a78808f31))

- **openwrt**: Send every DNS lookup through a VPN connection
  ([#1363](https://github.com/fhempy/fhempy/pull/1363),
  [`0a2694c`](https://github.com/fhempy/fhempy/commit/0a2694c419218acc19a8fb31e7b5141cb49a9ebc))

- **openwrt**: Switch DHCP and DNS for the home network on
  ([#1361](https://github.com/fhempy/fhempy/pull/1361),
  [`f7afff5`](https://github.com/fhempy/fhempy/commit/f7afff5eda3d90bc5f1012fae8048ed7c1e518e3))


## v2.32.4 (2026-12-17)

### Bug Fixes

- **openwrt**: Name the real cause when the router has no public address
  ([#1357](https://github.com/fhempy/fhempy/pull/1357),
  [`0fc93e3`](https://github.com/fhempy/fhempy/commit/0fc93e394097af8e2e0c97eb18267e115c80ec8f))


## v2.32.3 (2026-12-17)

### Bug Fixes

- **openwrt**: Hide switched off devices of the firmware VPN server
  ([#1355](https://github.com/fhempy/fhempy/pull/1355),
  [`7a9bcdb`](https://github.com/fhempy/fhempy/commit/7a9bcdb213629697175220de79f86a16b9d27c25))

- **openwrt**: Hide Wi-Fi settings on routers without Wi-Fi
  ([#1356](https://github.com/fhempy/fhempy/pull/1356),
  [`771514f`](https://github.com/fhempy/fhempy/commit/771514f29de071f3ef226c9883a6c2308dc30989))

- **openwrt**: Show the router firmware's own WireGuard server
  ([#1355](https://github.com/fhempy/fhempy/pull/1355),
  [`7a9bcdb`](https://github.com/fhempy/fhempy/commit/7a9bcdb213629697175220de79f86a16b9d27c25))


## v2.32.2 (2026-12-17)

### Bug Fixes

- **openwrt**: Delete removes key and data, new device starts with setup
  ([#1354](https://github.com/fhempy/fhempy/pull/1354),
  [`f84daba`](https://github.com/fhempy/fhempy/commit/f84dabad8d51027f871c996fb975bb115be1efae))

### Features

- **openwrt**: Read existing router settings ([#1353](https://github.com/fhempy/fhempy/pull/1353),
  [`5a0a24c`](https://github.com/fhempy/fhempy/commit/5a0a24cac4d848fbbbd9a56ed569feaf9dcb7b1f))


## v2.32.1 (2026-12-17)

### Bug Fixes

- **wireguard_client**: Read QR code photos in fhempy when the browser can't
  ([#1350](https://github.com/fhempy/fhempy/pull/1350),
  [`5d86f64`](https://github.com/fhempy/fhempy/commit/5d86f64208759d7ddabe50add7fecf68ae203440))

### Features

- **openwrt**: Live traffic per VPN device ([#1351](https://github.com/fhempy/fhempy/pull/1351),
  [`1ccb6e5`](https://github.com/fhempy/fhempy/commit/1ccb6e5520c5ad22d6fd6fbdfd70ec999c878b38))

- **openwrt**: Simpler, modern device page ([#1352](https://github.com/fhempy/fhempy/pull/1352),
  [`25b4555`](https://github.com/fhempy/fhempy/commit/25b455555efefb22a00f4192f9df2069ec53149f))


## v2.32.0 (2026-12-16)

### Bug Fixes

- **ci**: Tox installs everything from poetry.lock, no pip upgrade + downgrade
  ([#1340](https://github.com/fhempy/fhempy/pull/1340),
  [`2b8b772`](https://github.com/fhempy/fhempy/commit/2b8b772289ee06224ce323cc743d3042f2710946))

- **core**: Async-upnp-client 0.49.2 (security fixes, no redirects)
  ([#1334](https://github.com/fhempy/fhempy/pull/1334),
  [`70496e6`](https://github.com/fhempy/fhempy/commit/70496e6c979f1b7adb81eea4558587121acdc296))

- **esphome**: Esphome 2026.11.3 and esphome-device-builder 1.30.2
  ([#1339](https://github.com/fhempy/fhempy/pull/1339),
  [`a85ae13`](https://github.com/fhempy/fhempy/commit/a85ae1379a07906692b04c96ac6705f7247cf7a3))

- **esphome**: Install filelock 4.3 or newer instead of vulnerable 4.2.6
  ([#1332](https://github.com/fhempy/fhempy/pull/1332),
  [`069d0f8`](https://github.com/fhempy/fhempy/commit/069d0f805df4fa81744a748b09a68da1bcfe0a67))

- **gree_climate**: Greeclimate 4.3.6, clear message while temperature unit is unknown
  ([#1336](https://github.com/fhempy/fhempy/pull/1336),
  [`096300f`](https://github.com/fhempy/fhempy/commit/096300fdcf9ca7cca68cb9fc38558654e960bb24))

- **matter**: Device reports mark an offline node available again
  ([#1328](https://github.com/fhempy/fhempy/pull/1328),
  [`009b3a0`](https://github.com/fhempy/fhempy/commit/009b3a0dbbf734b0cc250188ac57bdab45109fef))

- **ring**: Ring_doorbell 0.11.2 (push listener retries failed registration)
  ([#1335](https://github.com/fhempy/fhempy/pull/1335),
  [`ac5109f`](https://github.com/fhempy/fhempy/commit/ac5109f0b2a12daa32d8a25cfd9eba5138acfb91))

- **skodaconnect**: Lxml 6.2.1 (completes security fix of 6.2.0)
  ([#1337](https://github.com/fhempy/fhempy/pull/1337),
  [`979988f`](https://github.com/fhempy/fhempy/commit/979988fddbbafd63c9b55c0ebc0372ba9067e890))

- **smlight_ble_proxy**: Pysmlight 0.6.3 ([#1338](https://github.com/fhempy/fhempy/pull/1338),
  [`88c97ef`](https://github.com/fhempy/fhempy/commit/88c97ef40c0f2a0b43a769a4f3d59970707f9ac6))

### Features

- **doctor**: Missing device references, outdated forecasts, unused Python environments
  ([#1331](https://github.com/fhempy/fhempy/pull/1331),
  [`1740f89`](https://github.com/fhempy/fhempy/commit/1740f892ad0cab987e2bf9b97ab52a017dae2a8b))

- **doif_editor**: Pause a rule for a while, it comes back on by itself
  ([#1329](https://github.com/fhempy/fhempy/pull/1329),
  [`0b4e293`](https://github.com/fhempy/fhempy/commit/0b4e293d48660fc7ca8b3667c834e37e8fa1ce30))

- **esphome**: Zeroconf 0.153.0 and aioesphomeapi 46.25.1 so esphome needs no own environment
  ([#1333](https://github.com/fhempy/fhempy/pull/1333),
  [`cef6b8b`](https://github.com/fhempy/fhempy/commit/cef6b8b2666a6c58708e74c6e6c2afdf4188e965))

- **google_translate_tts**: Google Translate speech as own text to speech module
  ([#1326](https://github.com/fhempy/fhempy/pull/1326),
  [`4c81851`](https://github.com/fhempy/fhempy/commit/4c81851f289af0fc9ef2f6406e94a468a4939701))

- **matter**: Update matter-server to 1.6.1 ([#1330](https://github.com/fhempy/fhempy/pull/1330),
  [`44b4cdc`](https://github.com/fhempy/fhempy/commit/44b4cdc18915bbbc5077ea81580ad9992903cc80))

- **openwrt**: Fixed IP address per device ([#1347](https://github.com/fhempy/fhempy/pull/1347),
  [`37572d8`](https://github.com/fhempy/fhempy/commit/37572d8f441efd91ea3a59b13b18bf75cfa63597))

- **openwrt**: Guest Wi-Fi with QR code and schedule
  ([#1346](https://github.com/fhempy/fhempy/pull/1346),
  [`483bdbe`](https://github.com/fhempy/fhempy/commit/483bdbefe9e4a5063c1e4736740054dd2c3fe479))

- **openwrt**: New module to manage OpenWrt routers
  ([#1344](https://github.com/fhempy/fhempy/pull/1344),
  [`3d91e9a`](https://github.com/fhempy/fhempy/commit/3d91e9af7c39486500bc21c209c6de2c985800cc))

- **openwrt**: Notify about new devices and block them
  ([#1349](https://github.com/fhempy/fhempy/pull/1349),
  [`be0efbe`](https://github.com/fhempy/fhempy/commit/be0efbe69ec436c4809536941c3ec41d2b0c8976))

- **openwrt**: Port forwards ([#1348](https://github.com/fhempy/fhempy/pull/1348),
  [`27d6968`](https://github.com/fhempy/fhempy/commit/27d696873b62086f3d3f8567aa1f0343c8361093))

- **openwrt**: Setup assistant and network setup
  ([#1345](https://github.com/fhempy/fhempy/pull/1345),
  [`82551a8`](https://github.com/fhempy/fhempy/commit/82551a8c7b097cd995443913e43f3d78ae51e057))


## v2.31.0 (2026-12-14)

### Bug Fixes

- **core**: Repair a damaged fhempy installation on start
  ([#1322](https://github.com/fhempy/fhempy/pull/1322),
  [`03d3d5d`](https://github.com/fhempy/fhempy/commit/03d3d5d7fa188f99d55caf5584dff8e36c3199b7))

- **wireguard_client**: Notes of the device page can be closed
  ([#1320](https://github.com/fhempy/fhempy/pull/1320),
  [`cf67414`](https://github.com/fhempy/fhempy/commit/cf6741488433986e23479cdbd956a73bebbddf94))

### Features

- **bose_soundtouch**: Speak through the shared core text to speech
  ([#1324](https://github.com/fhempy/fhempy/pull/1324),
  [`d9ac194`](https://github.com/fhempy/fhempy/commit/d9ac1940f13ebe895d1446637a05648d45094a29))

- **googlecast**: Speak through the shared core text to speech
  ([#1325](https://github.com/fhempy/fhempy/pull/1325),
  [`7f53294`](https://github.com/fhempy/fhempy/commit/7f53294e6ca94943b14c416c543bf7dc29b9ac92))

- **piper**: Local text to speech with Piper and shared core tts interface
  ([#1323](https://github.com/fhempy/fhempy/pull/1323),
  [`17c118b`](https://github.com/fhempy/fhempy/commit/17c118bef2f3e2d9d105ef0c8c2e4d4e5dab7fa9))

- **wireguard**: Choose and change access per device
  ([#1321](https://github.com/fhempy/fhempy/pull/1321),
  [`b3b67cd`](https://github.com/fhempy/fhempy/commit/b3b67cda05eb7b6e3f71687db17c9809dff454c1))


## v2.30.8 (2026-12-13)

### Features

- **system_update**: Nightly clean reboot (attr nightly_reboot)
  ([#1319](https://github.com/fhempy/fhempy/pull/1319),
  [`ad2b103`](https://github.com/fhempy/fhempy/commit/ad2b103890efb10f6ea2ecedfad9b09bab7c9d5b))


## v2.30.7 (2026-12-13)

### Bug Fixes

- **wireguard_client**: Marked traffic really goes through the VPN
  ([#1318](https://github.com/fhempy/fhempy/pull/1318),
  [`4291c2f`](https://github.com/fhempy/fhempy/commit/4291c2fd68613f1e21b3d4d6c654a221b2f6b77d))


## v2.30.6 (2026-12-13)

### Bug Fixes

- **wireguard_client**: Manage no longer fails with invalid interface
  ([#1317](https://github.com/fhempy/fhempy/pull/1317),
  [`a5f2f70`](https://github.com/fhempy/fhempy/commit/a5f2f70ea6089bfdf8445c8e8a1d13ea818f99d1))

- **wireguard_client**: Manage takes the tunnel over under its own name
  ([#1317](https://github.com/fhempy/fhempy/pull/1317),
  [`a5f2f70`](https://github.com/fhempy/fhempy/commit/a5f2f70ea6089bfdf8445c8e8a1d13ea818f99d1))

### Features

- **wireguard_client**: Manage takes the tunnel over under its own name
  ([#1317](https://github.com/fhempy/fhempy/pull/1317),
  [`a5f2f70`](https://github.com/fhempy/fhempy/commit/a5f2f70ea6089bfdf8445c8e8a1d13ea818f99d1))


## v2.30.5 (2026-12-13)

### Bug Fixes

- **esphome**: Build firmware and install packages with lowest priority
  ([#1316](https://github.com/fhempy/fhempy/pull/1316),
  [`c2f5887`](https://github.com/fhempy/fhempy/commit/c2f5887fed1a5f1250e762c246cb5269d6aac32d))


## v2.30.4 (2026-12-13)

### Features

- **core**: Staged device start when the system is busy
  ([#1315](https://github.com/fhempy/fhempy/pull/1315),
  [`544d0b4`](https://github.com/fhempy/fhempy/commit/544d0b46fcfa89cbd8bdd568a212289e54892399))


## v2.30.3 (2026-12-13)

### Bug Fixes

- **wireguard_client**: Hotspot name from NetworkManager's list, not the command line
  ([#1314](https://github.com/fhempy/fhempy/pull/1314),
  [`7c53008`](https://github.com/fhempy/fhempy/commit/7c53008ff8b82f1bdd318b6bfa964e8a90fb4b51))

### Features

- **wireguard_client**: Adjustable hotspot transmit power
  ([#1314](https://github.com/fhempy/fhempy/pull/1314),
  [`7c53008`](https://github.com/fhempy/fhempy/commit/7c53008ff8b82f1bdd318b6bfa964e8a90fb4b51))

- **wireguard_client**: Start the Wi-Fi hotspot later after boot
  ([#1314](https://github.com/fhempy/fhempy/pull/1314),
  [`7c53008`](https://github.com/fhempy/fhempy/commit/7c53008ff8b82f1bdd318b6bfa964e8a90fb4b51))

- **wireguard_client**: Start the Wi-Fi hotspot later and set its transmit power
  ([#1314](https://github.com/fhempy/fhempy/pull/1314),
  [`7c53008`](https://github.com/fhempy/fhempy/commit/7c53008ff8b82f1bdd318b6bfa964e8a90fb4b51))


## v2.30.2 (2026-12-13)

### Features

- **wireguard_client**: Manage a site with via_home (traffic devices)
  ([#1313](https://github.com/fhempy/fhempy/pull/1313),
  [`86718a4`](https://github.com/fhempy/fhempy/commit/86718a4336a12413d1f42513fd6d0c4c5d109234))


## v2.30.1 (2026-12-12)

### Bug Fixes

- **wireguard_client**: Use a running VPN connection as it is
  ([#1312](https://github.com/fhempy/fhempy/pull/1312),
  [`b4a44bd`](https://github.com/fhempy/fhempy/commit/b4a44bd646511c24f3e7cb0db5e6ab4494c0a5f4))


## v2.30.0 (2026-12-12)

### Features

- **wireguard_client**: New VPN client module ([#1309](https://github.com/fhempy/fhempy/pull/1309),
  [`a219741`](https://github.com/fhempy/fhempy/commit/a2197419ca7f835584a35c10adc19ecfe85ad03f))

- **wireguard_client**: Only selected services through the VPN
  ([#1310](https://github.com/fhempy/fhempy/pull/1310),
  [`6245e8c`](https://github.com/fhempy/fhempy/commit/6245e8c3285a0027e131394dad41c21c3cc8ac3b))

- **wireguard_client**: Own Wi-Fi hotspot through the VPN
  ([#1311](https://github.com/fhempy/fhempy/pull/1311),
  [`e892fc2`](https://github.com/fhempy/fhempy/commit/e892fc2e5ad7398a5d76e43eedae409d3cf3c655))


## v2.29.1 (2026-12-12)

### Bug Fixes

- **tuya_smartlife**: All devices get live updates after a restart
  ([#1308](https://github.com/fhempy/fhempy/pull/1308),
  [`f3a794d`](https://github.com/fhempy/fhempy/commit/f3a794dd8bd6dea1a0bbac796f766dd16b03d969))


## v2.29.0 (2026-12-10)

### Features

- **geosphere**: Official weather of GeoSphere Austria for an address
  ([#1302](https://github.com/fhempy/fhempy/pull/1302),
  [`373bddb`](https://github.com/fhempy/fhempy/commit/373bddbe6d5ef3ff71baf2e0bb532b8358bcac16))


## v2.28.4 (2026-12-10)

### Bug Fixes

- **bindingsio**: No error flood while a fhempy peer restarts
  ([#1301](https://github.com/fhempy/fhempy/pull/1301),
  [`1e44564`](https://github.com/fhempy/fhempy/commit/1e445644ab5da85ce11237c62ada13c01c37c25a))

- **esphome**: Update to esphome 2026.11.2 (filelock/pillow security fixes)
  ([#1297](https://github.com/fhempy/fhempy/pull/1297),
  [`5473e70`](https://github.com/fhempy/fhempy/commit/5473e70fefa4e15268b014fb20fbb9f8ba09ccbb))

- **nefit**: Own copy of aionefit with slixmpp 1.8.6 (CVE-2022-45197)
  ([#1300](https://github.com/fhempy/fhempy/pull/1300),
  [`a4649f2`](https://github.com/fhempy/fhempy/commit/a4649f236c864d1cd97cbd1e469cbcdde218cda9))

- **piclock**: Update pillow to 13.0.0 (security fixes)
  ([#1298](https://github.com/fhempy/fhempy/pull/1298),
  [`66b3681`](https://github.com/fhempy/fhempy/commit/66b368174e239599dabe4389ab02592dd6d47f84))

- **ring**: Update ring_doorbell to 0.11.0 for oauthlib 4 (security fixes)
  ([#1299](https://github.com/fhempy/fhempy/pull/1299),
  [`f0b9f31`](https://github.com/fhempy/fhempy/commit/f0b9f31b3e0850ff32a04cb6a396714942aba2ae))


## v2.28.3 (2026-12-09)

### Bug Fixes

- **alphaesscloud**: Back off while the AlphaESS cloud isn't reachable
  ([#1271](https://github.com/fhempy/fhempy/pull/1271),
  [`974a394`](https://github.com/fhempy/fhempy/commit/974a394e193503f27ecb92863fae2cc4e9e6480c))

- **autodiscovery**: Back off while an MQTT broker isn't reachable
  ([#1288](https://github.com/fhempy/fhempy/pull/1288),
  [`a805bb3`](https://github.com/fhempy/fhempy/commit/a805bb3067bf7069d39da21fadcff61b7f111ed2))

- **blue_connect**: Retry sooner after a failed update
  ([#1292](https://github.com/fhempy/fhempy/pull/1292),
  [`0725d80`](https://github.com/fhempy/fhempy/commit/0725d80ce1440dac6931289880482127301e3028))

- **ci**: Update FHEM controls file after each release
  ([#1296](https://github.com/fhempy/fhempy/pull/1296),
  [`5dc89ba`](https://github.com/fhempy/fhempy/commit/5dc89ba5beb16dc85e461e33a2e4708643ad9c71))

- **core**: Loop watchdog samples the stack fast enough on busy systems
  ([#1263](https://github.com/fhempy/fhempy/pull/1263),
  [`ab99033`](https://github.com/fhempy/fhempy/commit/ab9903304e132deaba4fa5225f8a678378f6643f))

- **core**: Loop watchdog samples the stack without reading sources
  ([#1263](https://github.com/fhempy/fhempy/pull/1263),
  [`ab99033`](https://github.com/fhempy/fhempy/commit/ab9903304e132deaba4fa5225f8a678378f6643f))

- **core**: No garbage collection while the watchdog samples the stack
  ([#1263](https://github.com/fhempy/fhempy/pull/1263),
  [`ab99033`](https://github.com/fhempy/fhempy/commit/ab9903304e132deaba4fa5225f8a678378f6643f))

- **ddnssde**: Back off while ddnss.de or the IP check fail
  ([#1277](https://github.com/fhempy/fhempy/pull/1277),
  [`dcdfa65`](https://github.com/fhempy/fhempy/commit/dcdfa658ebdb789a4b8afc9330ef7fbddf867f16))

- **dlna_dmr**: Back off while the renderer is offline
  ([#1284](https://github.com/fhempy/fhempy/pull/1284),
  [`3a08217`](https://github.com/fhempy/fhempy/commit/3a08217aadc78cb243de2bd23367a2c138b70ade))

- **doif_editor**: Device box answers without waiting for the rule index
  ([#1258](https://github.com/fhempy/fhempy/pull/1258),
  [`2e78c18`](https://github.com/fhempy/fhempy/commit/2e78c183f62d30029122117c7423a11b9394fe88))

- **energie_gv_at**: Back off while the API isn't reachable
  ([#1273](https://github.com/fhempy/fhempy/pull/1273),
  [`b02cf24`](https://github.com/fhempy/fhempy/commit/b02cf242a23148c731169cd470d281f55c776ea4))

- **eq3bt**: Back off while the thermostat isn't reachable
  ([#1287](https://github.com/fhempy/fhempy/pull/1287),
  [`f3f1553`](https://github.com/fhempy/fhempy/commit/f3f15535f56424cd8f639327ec2674038340dee0))

- **erelax_vaillant**: Back off while login or updates fail
  ([#1281](https://github.com/fhempy/fhempy/pull/1281),
  [`9b3c354`](https://github.com/fhempy/fhempy/commit/9b3c3547679ce4403e13a1f8ed8fbb744e245861))

- **gfprobt**: Back off while the device isn't reachable
  ([#1291](https://github.com/fhempy/fhempy/pull/1291),
  [`8729187`](https://github.com/fhempy/fhempy/commit/8729187a42bc1bdd0ee6115dfdeed05f97d9532e))

- **goodwe**: Back off while the inverter doesn't answer
  ([#1267](https://github.com/fhempy/fhempy/pull/1267),
  [`afb1eac`](https://github.com/fhempy/fhempy/commit/afb1eace0abd9a72b3be9ce76bfdf8a6fad91a67))

- **goodwe**: Drop unused import ([#1267](https://github.com/fhempy/fhempy/pull/1267),
  [`afb1eac`](https://github.com/fhempy/fhempy/commit/afb1eace0abd9a72b3be9ce76bfdf8a6fad91a67))

- **gree_climate**: Back off on the key of the state request
  ([#1278](https://github.com/fhempy/fhempy/pull/1278),
  [`62d6b07`](https://github.com/fhempy/fhempy/commit/62d6b07ad5e2759bc9f8f227dcd9778217e4fa0b))

- **gree_climate**: Back off while the air conditioner isn't found
  ([#1278](https://github.com/fhempy/fhempy/pull/1278),
  [`62d6b07`](https://github.com/fhempy/fhempy/commit/62d6b07ad5e2759bc9f8f227dcd9778217e4fa0b))

- **homekit**: Back off while the accessory doesn't answer
  ([#1285](https://github.com/fhempy/fhempy/pull/1285),
  [`fcb6a5b`](https://github.com/fhempy/fhempy/commit/fcb6a5b94dfba903c26e810433bf1ff70614439e))

- **huawei_modbus**: Back off while the inverter doesn't answer
  ([#1279](https://github.com/fhempy/fhempy/pull/1279),
  [`cd5dbfc`](https://github.com/fhempy/fhempy/commit/cd5dbfce7c3e062a33e1929b6ad1fe7b06b74013))

- **kia_hyundai**: Back off while login or updates of the legacy API fail
  ([#1276](https://github.com/fhempy/fhempy/pull/1276),
  [`9b925ca`](https://github.com/fhempy/fhempy/commit/9b925ca5fb59a306c1ba73572192dce2f7a430aa))

- **miflora**: Back off while the sensor isn't reachable
  ([#1289](https://github.com/fhempy/fhempy/pull/1289),
  [`9e9c52d`](https://github.com/fhempy/fhempy/commit/9e9c52d6d009dd190350032e3bc22871c869263f))

- **miflora**: Keep the library imports ([#1289](https://github.com/fhempy/fhempy/pull/1289),
  [`9e9c52d`](https://github.com/fhempy/fhempy/commit/9e9c52d6d009dd190350032e3bc22871c869263f))

- **miio**: Back off while the device doesn't answer instead of a retry every 30s
  ([#1262](https://github.com/fhempy/fhempy/pull/1262),
  [`13b8200`](https://github.com/fhempy/fhempy/commit/13b82003b2775dd5750045f6505a4b814caf54b6))

- **mitemp**: Back off while the sensor isn't reachable
  ([#1290](https://github.com/fhempy/fhempy/pull/1290),
  [`39e1144`](https://github.com/fhempy/fhempy/commit/39e114435f8a757a1314b1cae3fec4fe5e7591df))

- **mitemp**: Keep the library imports ([#1290](https://github.com/fhempy/fhempy/pull/1290),
  [`39e1144`](https://github.com/fhempy/fhempy/commit/39e114435f8a757a1314b1cae3fec4fe5e7591df))

- **mqtt_ha_discovery**: Back off while the MQTT broker isn't reachable
  ([#1286](https://github.com/fhempy/fhempy/pull/1286),
  [`25fb418`](https://github.com/fhempy/fhempy/commit/25fb418dbdc5241776c10bf05d2051ca26bdc2b7))

- **nefit**: Back off while the readings can't be requested
  ([#1268](https://github.com/fhempy/fhempy/pull/1268),
  [`ec56903`](https://github.com/fhempy/fhempy/commit/ec569037120e088a398eac05165878f319c240bf))

- **nespresso_ble**: Reconnect when the machine advertises, back off instead of a connect every 5
  minutes ([#1260](https://github.com/fhempy/fhempy/pull/1260),
  [`2003faa`](https://github.com/fhempy/fhempy/commit/2003faa6bf86951198c9c4777455d57512a1189c))

- **openmeteo_weather**: Use the core poll loop, back off while Open-Meteo is unreachable
  ([#1265](https://github.com/fhempy/fhempy/pull/1265),
  [`c907db0`](https://github.com/fhempy/fhempy/commit/c907db033699ac4e6b685e6eb7504f2924649a17))

- **prusalink**: Back off while the printer is off instead of asking every 30s
  ([#1266](https://github.com/fhempy/fhempy/pull/1266),
  [`3fc0c17`](https://github.com/fhempy/fhempy/commit/3fc0c179d17e2bf261d7ee9bb0934f52fbe575e0))

- **rct_power**: Back off while the inverter doesn't answer
  ([#1269](https://github.com/fhempy/fhempy/pull/1269),
  [`22ea912`](https://github.com/fhempy/fhempy/commit/22ea912702725867830b1c0999074d2e96919c62))

- **rct_power**: Drop unused import, keep api.py untouched
  ([#1269](https://github.com/fhempy/fhempy/pull/1269),
  [`22ea912`](https://github.com/fhempy/fhempy/commit/22ea912702725867830b1c0999074d2e96919c62))

- **seatconnect**: Back off while login or updates fail
  ([#1274](https://github.com/fhempy/fhempy/pull/1274),
  [`e35238b`](https://github.com/fhempy/fhempy/commit/e35238b91ae0548000f6b840bba1ffc2f7408273))

- **skodaconnect**: Back off while login or updates fail
  ([#1275](https://github.com/fhempy/fhempy/pull/1275),
  [`d0ba686`](https://github.com/fhempy/fhempy/commit/d0ba686f1ff524c7b72658e9e5de783bbf7b115c))

- **tibber**: Back off while the Tibber API isn't reachable
  ([#1283](https://github.com/fhempy/fhempy/pull/1283),
  [`930057f`](https://github.com/fhempy/fhempy/commit/930057f93faaf74e88867c9c0c0f1a625313cb0c))

- **tuya**: Broadcast listener without global statement and empty method
  ([#1261](https://github.com/fhempy/fhempy/pull/1261),
  [`3e943f7`](https://github.com/fhempy/fhempy/commit/3e943f7ede82697177f6606bb542d064ecfa32b5))

- **tuya**: Reconnect when an offline device broadcasts again, back off instead of retrying every
  minute ([#1261](https://github.com/fhempy/fhempy/pull/1261),
  [`3e943f7`](https://github.com/fhempy/fhempy/commit/3e943f7ede82697177f6606bb542d064ecfa32b5))

- **volvo_software_update**: Back off while the update page can't be fetched
  ([#1282](https://github.com/fhempy/fhempy/pull/1282),
  [`fcdafcd`](https://github.com/fhempy/fhempy/commit/fcdafcd35c2e13b6c965eeced5040a9f32fc94e9))

- **warema**: Back off while the WMS gateway isn't reachable
  ([#1280](https://github.com/fhempy/fhempy/pull/1280),
  [`4210de7`](https://github.com/fhempy/fhempy/commit/4210de7b25d31a22f501a34ecbe17ac285352f16))

- **wienerlinien**: Back off while the departures can't be fetched
  ([#1270](https://github.com/fhempy/fhempy/pull/1270),
  [`819da20`](https://github.com/fhempy/fhempy/commit/819da20c85b4c060eb84a18a9acf47112ad851a7))

- **wienerlinien**: Drop unused import ([#1270](https://github.com/fhempy/fhempy/pull/1270),
  [`819da20`](https://github.com/fhempy/fhempy/commit/819da20c85b4c060eb84a18a9acf47112ad851a7))

- **zappi**: Back off while the myenergi API isn't reachable
  ([#1272](https://github.com/fhempy/fhempy/pull/1272),
  [`5fb9059`](https://github.com/fhempy/fhempy/commit/5fb905925055b3837c0b975e42d435231b4a09ee))

### Features

- **core**: One retry behaviour for all modules (backoff, event wake-up, daily summary)
  ([#1259](https://github.com/fhempy/fhempy/pull/1259),
  [`3b838c5`](https://github.com/fhempy/fhempy/commit/3b838c5a7b19d13c6745a09735bed1cdf4f15fdf))

- **core**: One retry behaviour for all modules: backoff, event wake-up, daily summary
  ([#1265](https://github.com/fhempy/fhempy/pull/1265),
  [`c907db0`](https://github.com/fhempy/fhempy/commit/c907db033699ac4e6b685e6eb7504f2924649a17))

- **core**: One retry behaviour for all modules: backoff, event wake-up, daily summary
  ([#1264](https://github.com/fhempy/fhempy/pull/1264),
  [`b20c79b`](https://github.com/fhempy/fhempy/commit/b20c79bb8f6c4f5b516a50e9a4178a09b10e24bc))

- **core**: One retry behaviour for all modules: backoff, event wake-up, daily summary
  ([#1262](https://github.com/fhempy/fhempy/pull/1262),
  [`13b8200`](https://github.com/fhempy/fhempy/commit/13b82003b2775dd5750045f6505a4b814caf54b6))

- **core**: One retry behaviour for all modules: backoff, event wake-up, daily summary
  ([#1260](https://github.com/fhempy/fhempy/pull/1260),
  [`2003faa`](https://github.com/fhempy/fhempy/commit/2003faa6bf86951198c9c4777455d57512a1189c))

- **core**: One retry behaviour for all modules: backoff, event wake-up, daily summary
  ([#1261](https://github.com/fhempy/fhempy/pull/1261),
  [`3e943f7`](https://github.com/fhempy/fhempy/commit/3e943f7ede82697177f6606bb542d064ecfa32b5))

- **core**: One shared event record for timeline and habits
  ([#1294](https://github.com/fhempy/fhempy/pull/1294),
  [`74d9ed6`](https://github.com/fhempy/fhempy/commit/74d9ed6bae903bdce13f7ac8d6f059dd3885461d))

- **core**: Poll() runs the poll/reconnect loop for every module
  ([#1265](https://github.com/fhempy/fhempy/pull/1265),
  [`c907db0`](https://github.com/fhempy/fhempy/commit/c907db033699ac4e6b685e6eb7504f2924649a17))

- **core**: Poll() runs the poll/reconnect loop for every module
  ([#1264](https://github.com/fhempy/fhempy/pull/1264),
  [`b20c79b`](https://github.com/fhempy/fhempy/commit/b20c79bb8f6c4f5b516a50e9a4178a09b10e24bc))

- **doctor**: Link devices and rules, delete unused, log entry times
  ([#1257](https://github.com/fhempy/fhempy/pull/1257),
  [`0ddfce9`](https://github.com/fhempy/fhempy/commit/0ddfce9aa9dfe66916725e149392ee68c7018557))

- **doctor**: Top events of the last 24 hours and event diet
  ([#1293](https://github.com/fhempy/fhempy/pull/1293),
  [`d0b871e`](https://github.com/fhempy/fhempy/commit/d0b871ebe43511d0fcd00b1d5a18bd76b6c96451))

### Testing

- **core**: Poll loop test without bleak ([#1265](https://github.com/fhempy/fhempy/pull/1265),
  [`c907db0`](https://github.com/fhempy/fhempy/commit/c907db033699ac4e6b685e6eb7504f2924649a17))

- **core**: Poll loop test without bleak ([#1264](https://github.com/fhempy/fhempy/pull/1264),
  [`b20c79b`](https://github.com/fhempy/fhempy/commit/b20c79bb8f6c4f5b516a50e9a4178a09b10e24bc))

- **dlna_dmr**: Stop the update loop at the retry wait
  ([#1284](https://github.com/fhempy/fhempy/pull/1284),
  [`3a08217`](https://github.com/fhempy/fhempy/commit/3a08217aadc78cb243de2bd23367a2c138b70ade))


## v2.28.2 (2026-12-09)

### Bug Fixes

- **doif_editor**: Answer pending gets before the slow reply error log
  ([#1253](https://github.com/fhempy/fhempy/pull/1253),
  [`fc670a4`](https://github.com/fhempy/fhempy/commit/fc670a46a0a3970cbf58c46de12bbcb2ae90737a))

- **doif_editor**: Answer the automations overview from the last build
  ([#1256](https://github.com/fhempy/fhempy/pull/1256),
  [`280d2b1`](https://github.com/fhempy/fhempy/commit/280d2b134d9cf8d28e1d0cd40157f3d76d841298))

- **erelax_vaillant**: Create the http client off the event loop
  ([#1254](https://github.com/fhempy/fhempy/pull/1254),
  [`665a3e8`](https://github.com/fhempy/fhempy/commit/665a3e8795825fe57ea13f2c2e336f59c589bff7))

- **nespresso_ble**: Catch BLEError once, sensor read in own method
  ([#1255](https://github.com/fhempy/fhempy/pull/1255),
  [`3da09a5`](https://github.com/fhempy/fhempy/commit/3da09a5d1e4c49514f2a6d70350eef71c32f9cee))

- **nespresso_ble**: Unreachable machine is one warning, retried in the background
  ([#1255](https://github.com/fhempy/fhempy/pull/1255),
  [`3da09a5`](https://github.com/fhempy/fhempy/commit/3da09a5d1e4c49514f2a6d70350eef71c32f9cee))


## v2.28.1 (2026-12-09)

### Bug Fixes

- **bindingsio**: Send messages to fhempy completely
  ([#1250](https://github.com/fhempy/fhempy/pull/1250),
  [`5c84841`](https://github.com/fhempy/fhempy/commit/5c84841e36f341837ee786ff6f20be9790fd63c7))

- **ble_fitness**: Only one readings update waits for FHEM
  ([#1247](https://github.com/fhempy/fhempy/pull/1247),
  [`f487afc`](https://github.com/fhempy/fhempy/commit/f487afc08793fc7c7c1338212e42a8efd270926d))

- **core**: Read the device catalog in parts ([#1252](https://github.com/fhempy/fhempy/pull/1252),
  [`c32eb1f`](https://github.com/fhempy/fhempy/commit/c32eb1f60ebd76342e68db96ce2a7e37e03a56ed))

- **doif_editor**: Show automations after a restart instead of "no rules yet"
  ([#1249](https://github.com/fhempy/fhempy/pull/1249),
  [`006b7a4`](https://github.com/fhempy/fhempy/commit/006b7a4e527f46d1548f8b22a9a6e783ec6d63f3))

- **googlecast**: Delete TTS files on undefine without error
  ([#1246](https://github.com/fhempy/fhempy/pull/1246),
  [`40771b4`](https://github.com/fhempy/fhempy/commit/40771b493e4a81bec6dde1188079928a92f1c020))

- **habits**: Rule evaluation and history thinning don't block the event loop
  ([#1251](https://github.com/fhempy/fhempy/pull/1251),
  [`a22681b`](https://github.com/fhempy/fhempy/commit/a22681bccc4403b515fa906df27e92057cd6f84e))

- **volvo_software_update**: Parse the release page outside the event loop
  ([#1248](https://github.com/fhempy/fhempy/pull/1248),
  [`7ea1930`](https://github.com/fhempy/fhempy/commit/7ea19300d9c0bdec79da3594eb36153f01e56d0d))

### Refactoring

- **habits**: Split queued rule evaluation into smaller functions
  ([#1251](https://github.com/fhempy/fhempy/pull/1251),
  [`a22681b`](https://github.com/fhempy/fhempy/commit/a22681bccc4403b515fa906df27e92057cd6f84e))


## v2.28.0 (2026-12-09)

### Bug Fixes

- **autodiscovery**: State set right after define, not stuck at "Installation finished"
  ([#1206](https://github.com/fhempy/fhempy/pull/1206),
  [`3fb5ff5`](https://github.com/fhempy/fhempy/commit/3fb5ff56695217cd5aa540d1cb06510983777760))

- **bindingsio**: No connection errors while fhempy starts
  ([#1193](https://github.com/fhempy/fhempy/pull/1193),
  [`3ece111`](https://github.com/fhempy/fhempy/commit/3ece1114e7c95bd2dd57c166e6ef6c6d04b73eb0))

- **ble_monitor**: Define works without Bluetooth adapter
  ([#1216](https://github.com/fhempy/fhempy/pull/1216),
  [`2a86e76`](https://github.com/fhempy/fhempy/commit/2a86e7621a54559c45540d955daf7853b8fcf4a0))

- **bose_soundtouch**: Switch over from BOSEST without freezing FHEM
  ([#1222](https://github.com/fhempy/fhempy/pull/1222),
  [`4418c7a`](https://github.com/fhempy/fhempy/commit/4418c7ac207c8f5b32934422c4c82af88dde5c9a))

- **core**: A command FHEM didn't answer is no longer reported as success
  ([#1210](https://github.com/fhempy/fhempy/pull/1210),
  [`45b7431`](https://github.com/fhempy/fhempy/commit/45b743166b9c7f0a429721ec237a22121299fddb))

- **core**: Background loops start again after an unexpected error
  ([#1207](https://github.com/fhempy/fhempy/pull/1207),
  [`93f3b28`](https://github.com/fhempy/fhempy/commit/93f3b28b6c7a4bcc3c52fad18dcb65f964a233fc))

- **core**: Crash loops of zigbee2mqtt and Matter bridge back off
  ([#1225](https://github.com/fhempy/fhempy/pull/1225),
  [`00fec8d`](https://github.com/fhempy/fhempy/commit/00fec8d50471a2dcd7c8f8f1c088f3b7eb3bd429))

- **core**: Each FHEM event sent to fhempy once, not once per listening device
  ([#1199](https://github.com/fhempy/fhempy/pull/1199),
  [`e47dba2`](https://github.com/fhempy/fhempy/commit/e47dba2a8dfccd7db29fe2f5eb76a59224b61154))

- **core**: Failed package builds are not repeated after every restart
  ([#1234](https://github.com/fhempy/fhempy/pull/1234),
  [`fa3a85a`](https://github.com/fhempy/fhempy/commit/fa3a85adc79d9fe3068c5bc62e9fb54062b4e258))

- **core**: Failed package builds are not retried, apt hint for dbus-python and pybluez
  ([#1224](https://github.com/fhempy/fhempy/pull/1224),
  [`56851c3`](https://github.com/fhempy/fhempy/commit/56851c3671c319d0fd1255ed3132ac4b23843099))

- **core**: FHEM caches the get lists of fhempy devices
  ([#1232](https://github.com/fhempy/fhempy/pull/1232),
  [`22856f3`](https://github.com/fhempy/fhempy/commit/22856f3db7974d0123dc0bcc83a3b0bf832cb45c))

- **core**: FHEM doesn't wait for set lists while fhempy loads devices
  ([#1231](https://github.com/fhempy/fhempy/pull/1231),
  [`d9fd96e`](https://github.com/fhempy/fhempy/commit/d9fd96e25c1bf201db10531d9659d7c687b10694))

- **core**: First garbage freeze after the start doesn't block the loop
  ([#1194](https://github.com/fhempy/fhempy/pull/1194),
  [`55b3595`](https://github.com/fhempy/fhempy/commit/55b35959929b93268f070f3e9402232622088731))

- **core**: Hanging programs of a killed fhempy are stopped at the next start
  ([#1243](https://github.com/fhempy/fhempy/pull/1243),
  [`7aa93a0`](https://github.com/fhempy/fhempy/commit/7aa93a0250d2a48e2679a422521424fc6fb5b5b8))

- **core**: Modules are imported one after another at the start
  ([#1241](https://github.com/fhempy/fhempy/pull/1241),
  [`7922e0d`](https://github.com/fhempy/fhempy/commit/7922e0dabb1d29853c69207b6ebd31aa11e18cfc))

- **core**: No "Subroutine redefined" warnings when fhempy reloads updated FHEM modules
  ([#1205](https://github.com/fhempy/fhempy/pull/1205),
  [`1cd23d2`](https://github.com/fhempy/fhempy/commit/1cd23d2e5d4c3104aa604aec2b22b0c0d9145646))

- **core**: No error logs for a normal FHEM restart or a reboot without network
  ([#1211](https://github.com/fhempy/fhempy/pull/1211),
  [`fb291d0`](https://github.com/fhempy/fhempy/commit/fb291d0b7eb0effafdf68351f76c75b80cdd7ebc))

- **core**: Overload is not blamed on a module ([#1233](https://github.com/fhempy/fhempy/pull/1233),
  [`de665ea`](https://github.com/fhempy/fhempy/commit/de665ea96b920d7adb6dc76fec165574679e1c14))

- **core**: Requirements and manifests are read once at startup
  ([#1235](https://github.com/fhempy/fhempy/pull/1235),
  [`55c7f54`](https://github.com/fhempy/fhempy/commit/55c7f5499a053cb4ded2087a84250b08f66a55af))

- **core**: Start child processes outside the event loop
  ([#1223](https://github.com/fhempy/fhempy/pull/1223),
  [`0e6c269`](https://github.com/fhempy/fhempy/commit/0e6c2690cd99ad89b05957561f1462f1f064def1))

- **core**: Startup regression test follows the doctor log grouping
  ([#1185](https://github.com/fhempy/fhempy/pull/1185),
  [`5db5106`](https://github.com/fhempy/fhempy/commit/5db5106119f49299243e479c25ac1064fbcf1268))

- **core**: Uv installs write .pyc files, first start after an update imports twice as fast
  ([#1196](https://github.com/fhempy/fhempy/pull/1196),
  [`8a9a15d`](https://github.com/fhempy/fhempy/commit/8a9a15d7b1d51da8e2038cdb36bf38ad49aaa466))

- **core**: Worker processes filter repeated log lines, wrong log arguments are logged
  ([#1226](https://github.com/fhempy/fhempy/pull/1226),
  [`a8b312f`](https://github.com/fhempy/fhempy/commit/a8b312f0f1f9f40c49d397db950ae8631441c7bb))

- **core**: Zygote takes only the worker group from the request
  ([#1203](https://github.com/fhempy/fhempy/pull/1203),
  [`fcca245`](https://github.com/fhempy/fhempy/commit/fcca24500bcd57b25050d3f2e789e5b6a39e034a))

- **dashboard**: App files gzipped and with ETag, tablets load 73 % less
  ([#1197](https://github.com/fhempy/fhempy/pull/1197),
  [`42f50a6`](https://github.com/fhempy/fhempy/commit/42f50a6cab3461107f890f48b6b0d8d8b25fccdb))

- **dashboard**: No server after Undefine during Define
  ([#1230](https://github.com/fhempy/fhempy/pull/1230),
  [`28ed5c8`](https://github.com/fhempy/fhempy/commit/28ed5c870aa1ec0afea403812d10945f7fc7875e))

- **deps**: Lock certifi 2026.11.20 and idna 3.21
  ([#1229](https://github.com/fhempy/fhempy/pull/1229),
  [`aa27d7b`](https://github.com/fhempy/fhempy/commit/aa27d7b2f6377eb5a4333ed235dc4b4f4d3366ca))

- **doctor**: Check after save or delete works again
  ([#1242](https://github.com/fhempy/fhempy/pull/1242),
  [`8762c70`](https://github.com/fhempy/fhempy/commit/8762c702efe18a6902c52c7cceb450db8f21706b))

- **getting_started**: Chosen language shown as selected, not the other one
  ([#1213](https://github.com/fhempy/fhempy/pull/1213),
  [`5417e75`](https://github.com/fhempy/fhempy/commit/5417e7533bc51b67cdb51bd0e3e1e34298da5962))

- **github_backup**: An unusable backup_files pattern doesn't stop the daily backups
  ([#1208](https://github.com/fhempy/fhempy/pull/1208),
  [`a97e42e`](https://github.com/fhempy/fhempy/commit/a97e42e657fac84cf3e90a441175d1ff6b12077d))

- **habits**: History import works with FHEM language DE
  ([#1209](https://github.com/fhempy/fhempy/pull/1209),
  [`57849dc`](https://github.com/fhempy/fhempy/commit/57849dc8b1a7086f33a39dd4fde3bc647f577ee2))

- **habits**: Load stored history outside the event loop
  ([#1218](https://github.com/fhempy/fhempy/pull/1218),
  [`9202e87`](https://github.com/fhempy/fhempy/commit/9202e871750f55eab6956f5104e46ab1d444d7cd))

- **home_organizer**: Pinned f18 menu doesn't cover the page anymore
  ([#1212](https://github.com/fhempy/fhempy/pull/1212),
  [`1d3590a`](https://github.com/fhempy/fhempy/commit/1d3590a700ced779890b64ae1105997d3d975959))

- **huawei_modbus**: State shows the power or offline
  ([#1217](https://github.com/fhempy/fhempy/pull/1217),
  [`bbe9218`](https://github.com/fhempy/fhempy/commit/bbe9218b7fd42fb64bd8758c7d752f594f52fecc))

- **mitemp2**: Configure the sensor after every connect
  ([#1227](https://github.com/fhempy/fhempy/pull/1227),
  [`80fe03f`](https://github.com/fhempy/fhempy/commit/80fe03f4b3cb3932979fcc19f966a0b28290b302))

- **notifications**: No set through FHEM while the notification device starts
  ([#1214](https://github.com/fhempy/fhempy/pull/1214),
  [`02a6aab`](https://github.com/fhempy/fhempy/commit/02a6aab100595fa9d99def55e63cb1fece3ae07f))

- **notifications**: Remove notifications of deleted devices
  ([#1173](https://github.com/fhempy/fhempy/pull/1173),
  [`69a475a`](https://github.com/fhempy/fhempy/commit/69a475af456e811e9e407c4ff234fd2bb260a3ed))

- **notifications**: Smaller functions (Sonar complexity), safe global event parsing
  ([#1173](https://github.com/fhempy/fhempy/pull/1173),
  [`69a475a`](https://github.com/fhempy/fhempy/commit/69a475af456e811e9e407c4ff234fd2bb260a3ed))

- **object_detection**: Start runs once, stop works without a picture
  ([#1245](https://github.com/fhempy/fhempy/pull/1245),
  [`71c8502`](https://github.com/fhempy/fhempy/commit/71c85028daca86ce991424b743781e67715cb1c9))

- **pyit600**: Gateway requests work again with async-timeout 5
  ([#1215](https://github.com/fhempy/fhempy/pull/1215),
  [`eede89d`](https://github.com/fhempy/fhempy/commit/eede89d36e709af00a5dac32e57e0d3d3a077693))

- **rct_power**: No 'Unknown RCT object' warning for an empty device_readings
  ([#1228](https://github.com/fhempy/fhempy/pull/1228),
  [`e24a7d1`](https://github.com/fhempy/fhempy/commit/e24a7d13f11a472bcb16a1be36fe925fd3b46545))

- **search**: Build the device list outside the event loop
  ([#1219](https://github.com/fhempy/fhempy/pull/1219),
  [`580c985`](https://github.com/fhempy/fhempy/commit/580c985a7ffc7467da9ae6a461593e6e7c87d3ce))

- **system_update**: No apt-get simulation at every start
  ([#1236](https://github.com/fhempy/fhempy/pull/1236),
  [`460286e`](https://github.com/fhempy/fhempy/commit/460286e0c383120e3944acdf751e249739b953cd))

- **timeline**: Test of frequent readings works shortly after midnight
  ([#1238](https://github.com/fhempy/fhempy/pull/1238),
  [`999d134`](https://github.com/fhempy/fhempy/commit/999d134b37b4c493379c9d4ca79e6c457adf4d26))

- **timeline**: View all_events for modules which read the database
  ([#1198](https://github.com/fhempy/fhempy/pull/1198),
  [`02ade23`](https://github.com/fhempy/fhempy/commit/02ade232b1561fc91f6e44b0ed0266e237907229))

- **tuya_cloud**: Tuya and Meross cloud setups close their connection on delete
  ([#1204](https://github.com/fhempy/fhempy/pull/1204),
  [`8e6ad75`](https://github.com/fhempy/fhempy/commit/8e6ad75d2a8738b0ca153d25ba5be31bb523d716))

- **warema**: Set up/down/position before the gateway answered
  ([#1244](https://github.com/fhempy/fhempy/pull/1244),
  [`0fb3469`](https://github.com/fhempy/fhempy/commit/0fb3469934387b9f8826c19e4d06a8bad2d6f30b))

- **zappi**: Load CA certificates once, not on every request
  ([#1220](https://github.com/fhempy/fhempy/pull/1220),
  [`e0909e4`](https://github.com/fhempy/fhempy/commit/e0909e437a8a812682d8c49b0e8135d60e1a2864))

- **zeroconf**: Skip WireGuard and other tunnel interfaces for mDNS
  ([#1221](https://github.com/fhempy/fhempy/pull/1221),
  [`168e00f`](https://github.com/fhempy/fhempy/commit/168e00f94e6fded5eda4ffd9b829edf59fd52670))

- **zigbee2mqtt**: Npm and pnpm are only started to install
  ([#1237](https://github.com/fhempy/fhempy/pull/1237),
  [`62d1b30`](https://github.com/fhempy/fhempy/commit/62d1b30cae727fc099cf10efc1ced416c166633c))

### Features

- **autodiscovery**: Found devices in the notification center
  ([#1175](https://github.com/fhempy/fhempy/pull/1175),
  [`290b9a9`](https://github.com/fhempy/fhempy/commit/290b9a91c97845958bf90d2d5faab191355ad6a2))

- **bmw**: Expired login in the notification center
  ([#1180](https://github.com/fhempy/fhempy/pull/1180),
  [`c3da8b8`](https://github.com/fhempy/fhempy/commit/c3da8b8d3d7187e66653e4457a4ed551c43d9c54))

- **core**: New fhempy version in the notification center
  ([#1184](https://github.com/fhempy/fhempy/pull/1184),
  [`ece5e1e`](https://github.com/fhempy/fhempy/commit/ece5e1edec2687e0df207a2afde9190a12c3ea7a))

- **core**: One connection reading for all modules, expired logins in doctor and dashboard
  ([#1201](https://github.com/fhempy/fhempy/pull/1201),
  [`a4111a5`](https://github.com/fhempy/fhempy/commit/a4111a5f34fba1c13ee677b61a4eefe80f5a3078))

- **core**: Shared device catalog, after a change only that device is read again
  ([#1200](https://github.com/fhempy/fhempy/pull/1200),
  [`848d1b9`](https://github.com/fhempy/fhempy/commit/848d1b919d5bbbe48905c2b4ab380318e6596abe))

- **core**: Workers forked from a preloaded zygote
  ([#1203](https://github.com/fhempy/fhempy/pull/1203),
  [`fcca245`](https://github.com/fhempy/fhempy/commit/fcca24500bcd57b25050d3f2e789e5b6a39e034a))

- **dashboard**: A change of one device reads only this device again
  ([#1239](https://github.com/fhempy/fhempy/pull/1239),
  [`56c660e`](https://github.com/fhempy/fhempy/commit/56c660ec0fbdce2d7e01a43fd976944d8ba2283d))

- **doctor**: A change of one device reads only this device again
  ([#1240](https://github.com/fhempy/fhempy/pull/1240),
  [`1ed610e`](https://github.com/fhempy/fhempy/commit/1ed610eabb01f45a268fadf24d6ce1141d3b170e))

- **doctor**: Open errors in the notification center
  ([#1186](https://github.com/fhempy/fhempy/pull/1186),
  [`5fe0008`](https://github.com/fhempy/fhempy/commit/5fe0008d1e275208078ec82f43206b731a7bf13a))

- **esphome**: Devices with older firmware in the notification center
  ([#1192](https://github.com/fhempy/fhempy/pull/1192),
  [`ce0878d`](https://github.com/fhempy/fhempy/commit/ce0878dbb7c00626d94f460b9eb0cc45aae3de0c))

- **fusionsolar**: Refused login in the notification center
  ([#1178](https://github.com/fhempy/fhempy/pull/1178),
  [`95b4205`](https://github.com/fhempy/fhempy/commit/95b42059ce8e1d2fc4f84bac8d14204ecd1f8a75))

- **getting_started**: Checklist for a new FHEM, each step with one button
  ([#1202](https://github.com/fhempy/fhempy/pull/1202),
  [`4e91651`](https://github.com/fhempy/fhempy/commit/4e91651790531e11063707602974c198dbf1545d))

- **github_backup**: Failed backup in the notification center
  ([#1187](https://github.com/fhempy/fhempy/pull/1187),
  [`8a42627`](https://github.com/fhempy/fhempy/commit/8a42627620645fb2b3883286b89dce8e834c1ad4))

- **habits**: Suggested automations in the notification center
  ([#1190](https://github.com/fhempy/fhempy/pull/1190),
  [`bf73a93`](https://github.com/fhempy/fhempy/commit/bf73a93bb4c8323d1f36c6874a51f3b378504a3c))

- **heating_control**: Unreachable thermostats and low batteries in the notification center
  ([#1188](https://github.com/fhempy/fhempy/pull/1188),
  [`273fe5f`](https://github.com/fhempy/fhempy/commit/273fe5fdbff97e2f012d41e959b925fca43eed20))

- **kia_hyundai**: Refused Pleos login in the notification center
  ([#1182](https://github.com/fhempy/fhempy/pull/1182),
  [`a7ea590`](https://github.com/fhempy/fhempy/commit/a7ea5905797a10b869b57867da6248d8a6fcd015))

- **matter**: Device firmware updates in the notification center
  ([#1191](https://github.com/fhempy/fhempy/pull/1191),
  [`5bfb8c7`](https://github.com/fhempy/fhempy/commit/5bfb8c70f162fa14036b6958ba6e46d058955ebf))

- **notifications**: Buttons which open a page (notify.link)
  ([#1173](https://github.com/fhempy/fhempy/pull/1173),
  [`69a475a`](https://github.com/fhempy/fhempy/commit/69a475af456e811e9e407c4ff234fd2bb260a3ed))

- **notifications**: Login_failed/login_ok helpers for cloud modules
  ([#1173](https://github.com/fhempy/fhempy/pull/1173),
  [`69a475a`](https://github.com/fhempy/fhempy/commit/69a475af456e811e9e407c4ff234fd2bb260a3ed))

- **notifications**: Modern bell icon at the top right, command field ends before it
  ([#1173](https://github.com/fhempy/fhempy/pull/1173),
  [`69a475a`](https://github.com/fhempy/fhempy/commit/69a475af456e811e9e407c4ff234fd2bb260a3ed))

- **notifications**: Notification center with buttons in FHEMWEB
  ([#1173](https://github.com/fhempy/fhempy/pull/1173),
  [`69a475a`](https://github.com/fhempy/fhempy/commit/69a475af456e811e9e407c4ff234fd2bb260a3ed))

- **remote_access**: Problems and expiring Tailscale login in the notification center
  ([#1189](https://github.com/fhempy/fhempy/pull/1189),
  [`afef64b`](https://github.com/fhempy/fhempy/commit/afef64b08dc8998ad27d6d99c496b83db7c1da1b))

- **ring**: Expired login in the notification center
  ([#1176](https://github.com/fhempy/fhempy/pull/1176),
  [`6f2c202`](https://github.com/fhempy/fhempy/commit/6f2c202c000caaa039efae64ee07f26b6b99401a))

- **search**: Search button at the top right, outside the command field
  ([#1195](https://github.com/fhempy/fhempy/pull/1195),
  [`48ee18d`](https://github.com/fhempy/fhempy/commit/48ee18dcf77d5e4d4bff44325c50c4afc9ea312b))

- **system_update**: Waiting updates, reboot and problems in the notification center
  ([#1183](https://github.com/fhempy/fhempy/pull/1183),
  [`f83f88a`](https://github.com/fhempy/fhempy/commit/f83f88a0428d82f8266036a41c59f9767929c89a))

- **timeline**: Compact database, events stored per series (58 % smaller)
  ([#1198](https://github.com/fhempy/fhempy/pull/1198),
  [`02ade23`](https://github.com/fhempy/fhempy/commit/02ade232b1561fc91f6e44b0ed0266e237907229))

- **tuya_smartlife**: Expired login in the notification center
  ([#1179](https://github.com/fhempy/fhempy/pull/1179),
  [`1a0f9b3`](https://github.com/fhempy/fhempy/commit/1a0f9b3bc16b5955237d48427c308818d0df9973))

- **voice_assistant**: Talk to FHEM by voice or text with Gemini, Claude or Ollama
  ([#1177](https://github.com/fhempy/fhempy/pull/1177),
  [`b592ca7`](https://github.com/fhempy/fhempy/commit/b592ca747c896abfcf72c50f34e89d9780acb244))

- **volvo**: One-time password and refused login in the notification center
  ([#1181](https://github.com/fhempy/fhempy/pull/1181),
  [`dcf10d4`](https://github.com/fhempy/fhempy/commit/dcf10d43659663676ca7997918d04044ad965f9d))

- **zigbee2mqtt**: New Zigbee2MQTT version in the notification center
  ([#1174](https://github.com/fhempy/fhempy/pull/1174),
  [`0dc32c1`](https://github.com/fhempy/fhempy/commit/0dc32c1c395cc68ddba3984eda8bb11ebb59d977))

### Testing

- **core**: Reset update notification state in the update test fixture
  ([#1184](https://github.com/fhempy/fhempy/pull/1184),
  [`ece5e1e`](https://github.com/fhempy/fhempy/commit/ece5e1edec2687e0df207a2afde9190a12c3ea7a))

- **core**: Startup regression tests for a slow machine
  ([#1172](https://github.com/fhempy/fhempy/pull/1172),
  [`d46b9de`](https://github.com/fhempy/fhempy/commit/d46b9de291425a701eb110cfbf77f4668901e4f3))


## v2.27.7 (2026-12-07)

### Bug Fixes

- **bindingsio**: Give a busy fhempy more time before closing the connection
  ([#1166](https://github.com/fhempy/fhempy/pull/1166),
  [`bfcdfbb`](https://github.com/fhempy/fhempy/commit/bfcdfbbca547cb4dcac940e004e884fa749da808))

- **core**: Load libc without ldconfig and spread the first gc freeze of workers
  ([#1167](https://github.com/fhempy/fhempy/pull/1167),
  [`7db2ac5`](https://github.com/fhempy/fhempy/commit/7db2ac518e52a90628ad327b3499353e03a157b5))

- **doctor**: Group log lines outside the event loop
  ([#1169](https://github.com/fhempy/fhempy/pull/1169),
  [`469ce77`](https://github.com/fhempy/fhempy/commit/469ce7721a450e29a5f1075e6254ad7f29a277fc))

- **tuya**: Empty or invalid tuya_spec attributes don't break Define
  ([#1168](https://github.com/fhempy/fhempy/pull/1168),
  [`ed82a71`](https://github.com/fhempy/fhempy/commit/ed82a716913f18119e246b8bd34d4a0452fbc2e0))

### Features

- **doctor**: History of errors and warnings per hour and day
  ([#1171](https://github.com/fhempy/fhempy/pull/1171),
  [`0acc3f1`](https://github.com/fhempy/fhempy/commit/0acc3f1a533004f377214d6a8451f5942ea49f04))

- **doctor**: Mark all errors and warnings as read
  ([#1170](https://github.com/fhempy/fhempy/pull/1170),
  [`d210622`](https://github.com/fhempy/fhempy/commit/d2106220362ccd08e1fee1de3f81dd2bfb0adf44))


## v2.27.6 (2026-12-06)

### Bug Fixes

- **bt_presence**: Read RSSI without pybluez hci_send_req
  ([#1159](https://github.com/fhempy/fhempy/pull/1159),
  [`8ae8746`](https://github.com/fhempy/fhempy/commit/8ae8746814c8a7794fe996e9653604c65450873c))

- **core**: Dependencies replaced by uv overrides count as satisfied
  ([#1160](https://github.com/fhempy/fhempy/pull/1160),
  [`f2d2cd2`](https://github.com/fhempy/fhempy/commit/f2d2cd2be7632467ab345af41998e8eba4b5af04))

- **core**: Don't log installed package metadata
  ([#1160](https://github.com/fhempy/fhempy/pull/1160),
  [`f2d2cd2`](https://github.com/fhempy/fhempy/commit/f2d2cd2be7632467ab345af41998e8eba4b5af04))

- **core**: Error logging with a library imported by another thread
  ([#1158](https://github.com/fhempy/fhempy/pull/1158),
  [`d3e599d`](https://github.com/fhempy/fhempy/commit/d3e599d483ebd2ff0cccfbe62b9d93435ee634aa))

- **core**: Read installed package metadata outside the event loop
  ([#1157](https://github.com/fhempy/fhempy/pull/1157),
  [`5042f60`](https://github.com/fhempy/fhempy/commit/5042f600c33c0ccdc16b85e00a178b98c91e23b8))

- **core**: Repair installed dependencies with a wrong version
  ([#1160](https://github.com/fhempy/fhempy/pull/1160),
  [`f2d2cd2`](https://github.com/fhempy/fhempy/commit/f2d2cd2be7632467ab345af41998e8eba4b5af04))

- **core**: Send only changed FHEM files on module install
  ([#1156](https://github.com/fhempy/fhempy/pull/1156),
  [`a41b83d`](https://github.com/fhempy/fhempy/commit/a41b83d3ada2be6b1aa3c43e15812ffc3c00629e))


## v2.27.5 (2026-12-06)

### Bug Fixes

- **bose_soundtouch**: Speak/notify as stream, no mDNS search on every reconnect
  ([#1154](https://github.com/fhempy/fhempy/pull/1154),
  [`7c7e0d7`](https://github.com/fhempy/fhempy/commit/7c7e0d77872d27ec3688e49f99d90ac5ad615219))

- **timeline**: Gets answer right away, story read from its own index
  ([#1155](https://github.com/fhempy/fhempy/pull/1155),
  [`41c2b73`](https://github.com/fhempy/fhempy/commit/41c2b7337dfba84dfbd810eb18e6942418f2a0ce))


## v2.27.4 (2026-12-06)

### Bug Fixes

- **bose_soundtouch**: Take over from AfterTouch even if it can't check the speaker
  ([#1153](https://github.com/fhempy/fhempy/pull/1153),
  [`d889e01`](https://github.com/fhempy/fhempy/commit/d889e01a3755dc200fdc8e9278bf7150e9740340))


## v2.27.3 (2026-12-06)

### Bug Fixes

- **bose_soundtouch**: Undo AfterTouch/soundcork speaker changes on take over
  ([#1152](https://github.com/fhempy/fhempy/pull/1152),
  [`da7993e`](https://github.com/fhempy/fhempy/commit/da7993e7d1348dbcc52e2898b02e0d70af1bf359))


## v2.27.2 (2026-12-06)

### Bug Fixes

- **search**: Suggest set commands and values after "set <device>", also by alias
  ([#1151](https://github.com/fhempy/fhempy/pull/1151),
  [`4fede33`](https://github.com/fhempy/fhempy/commit/4fede33f3129335d92fd5b68aac8da406625ff68))

- **search**: Suggest set commands and values, also by alias
  ([#1151](https://github.com/fhempy/fhempy/pull/1151),
  [`4fede33`](https://github.com/fhempy/fhempy/commit/4fede33f3129335d92fd5b68aac8da406625ff68))

### Features

- **installer**: New & updated view of the most recently added and updated modules
  ([#1150](https://github.com/fhempy/fhempy/pull/1150),
  [`c550070`](https://github.com/fhempy/fhempy/commit/c5500708929b9fbd16876f090ad0a662c9b9f2cf))

### Refactoring

- **search**: Split command completion into smaller functions
  ([#1151](https://github.com/fhempy/fhempy/pull/1151),
  [`4fede33`](https://github.com/fhempy/fhempy/commit/4fede33f3129335d92fd5b68aac8da406625ff68))


## v2.27.1 (2026-12-06)

### Bug Fixes

- **bose_soundtouch**: AfterTouch hint on the device page, one click take over
  ([#1148](https://github.com/fhempy/fhempy/pull/1148),
  [`ea6208d`](https://github.com/fhempy/fhempy/commit/ea6208d3d3b447004847ec29604f67cb1a1442c7))

- **search**: Search button clearly visible inside the command field
  ([#1149](https://github.com/fhempy/fhempy/pull/1149),
  [`287e1f0`](https://github.com/fhempy/fhempy/commit/287e1f052cdcadd255fdab0bcc5ad99d2e76f627))


## v2.27.0 (2026-12-05)

### Bug Fixes

- **core**: No event loop warnings while fhempy restarts
  ([#1139](https://github.com/fhempy/fhempy/pull/1139),
  [`a7f9a59`](https://github.com/fhempy/fhempy/commit/a7f9a590d05fc982f1fdb5b26c4821fc91ecf75a))

- **deps**: Bump filelock from 4.2.4 to 4.3.0 in /.github/requirements
  ([#1136](https://github.com/fhempy/fhempy/pull/1136),
  [`fbb26f9`](https://github.com/fhempy/fhempy/commit/fbb26f9ec65badfd6872bc478669e51899c84f07))

- **deps**: Bump lxml from 6.1.3 to 6.2.0 ([#1118](https://github.com/fhempy/fhempy/pull/1118),
  [`3d8e406`](https://github.com/fhempy/fhempy/commit/3d8e40608d4b3c006a1407566df1482e901dd7fc))

- **deps**: Bump tox from 4.67.12 to 4.67.17 ([#1120](https://github.com/fhempy/fhempy/pull/1120),
  [`51808d7`](https://github.com/fhempy/fhempy/commit/51808d75f1ea60815e8e46107022840ff3315905))

- **deps**: Bump tox from 4.67.16 to 4.67.17 in /.github/requirements
  ([#1133](https://github.com/fhempy/fhempy/pull/1133),
  [`4afedf6`](https://github.com/fhempy/fhempy/commit/4afedf643595f94719f9d589dc8765aef78110d5))

- **deps**: Bump uv from 0.13.7 to 0.13.10 ([#1117](https://github.com/fhempy/fhempy/pull/1117),
  [`6e01f18`](https://github.com/fhempy/fhempy/commit/6e01f18862d12e1f56e62e12a249b7c564783ca4))

- **deps-dev**: Bump asyncssh from 2.24.1 to 2.24.2
  ([#1119](https://github.com/fhempy/fhempy/pull/1119),
  [`46bb1d4`](https://github.com/fhempy/fhempy/commit/46bb1d4ad731877866ea5390d95a3f7588a59cdf))

- **deps-dev**: Bump habluetooth from 7.2.0 to 7.2.1
  ([#1121](https://github.com/fhempy/fhempy/pull/1121),
  [`e7b041f`](https://github.com/fhempy/fhempy/commit/e7b041f0e4999a846c525996ec6f2f6f5915f49e))

- **deps-dev**: Bump lxml from 6.1.3 to 6.2.0 ([#1118](https://github.com/fhempy/fhempy/pull/1118),
  [`3d8e406`](https://github.com/fhempy/fhempy/commit/3d8e40608d4b3c006a1407566df1482e901dd7fc))

- **doctor**: Harmless FHEM log lines are no errors, rules with missing devices
  ([#1147](https://github.com/fhempy/fhempy/pull/1147),
  [`89cc408`](https://github.com/fhempy/fhempy/commit/89cc408af35601b9512b5e5b448d67e7a877cde7))

- **doctor**: Icon for rules with missing devices
  ([#1147](https://github.com/fhempy/fhempy/pull/1147),
  [`89cc408`](https://github.com/fhempy/fhempy/commit/89cc408af35601b9512b5e5b448d67e7a877cde7))

- **doctor**: Page waits for the result of slow checks and fixes
  ([#1147](https://github.com/fhempy/fhempy/pull/1147),
  [`89cc408`](https://github.com/fhempy/fhempy/commit/89cc408af35601b9512b5e5b448d67e7a877cde7))

- **doctor**: Perl warnings of one place are one group
  ([#1147](https://github.com/fhempy/fhempy/pull/1147),
  [`89cc408`](https://github.com/fhempy/fhempy/commit/89cc408af35601b9512b5e5b448d67e7a877cde7))

- **doif_editor**: '1 hint' instead of '1 hints' in the code editor
  ([#1146](https://github.com/fhempy/fhempy/pull/1146),
  [`648f116`](https://github.com/fhempy/fhempy/commit/648f1164bb123813b12ab221fe5fa83156e85684))

- **doif_editor**: Switching back from code view keeps a saved rule saved
  ([#1146](https://github.com/fhempy/fhempy/pull/1146),
  [`648f116`](https://github.com/fhempy/fhempy/commit/648f1164bb123813b12ab221fe5fa83156e85684))

- **esphome_ble_proxy**: Bump habluetooth from 7.2.0 to 7.2.1
  ([#1121](https://github.com/fhempy/fhempy/pull/1121),
  [`e7b041f`](https://github.com/fhempy/fhempy/commit/e7b041f0e4999a846c525996ec6f2f6f5915f49e))

- **home_organizer**: Clearer 'Not a room' button, '1 device'
  ([#1145](https://github.com/fhempy/fhempy/pull/1145),
  [`d3e4819`](https://github.com/fhempy/fhempy/commit/d3e4819e57537dfffd470d92d7995c335c7ec260))

- **home_organizer**: Dummies which stand for a device without room are listed
  ([#1145](https://github.com/fhempy/fhempy/pull/1145),
  [`d3e4819`](https://github.com/fhempy/fhempy/commit/d3e4819e57537dfffd470d92d7995c335c7ec260))

- **home_organizer**: Fold the technical groups in every FHEMWEB style
  ([#1145](https://github.com/fhempy/fhempy/pull/1145),
  [`d3e4819`](https://github.com/fhempy/fhempy/commit/d3e4819e57537dfffd470d92d7995c335c7ec260))

- **home_organizer**: Moving a device into a room removes Unsorted
  ([#1145](https://github.com/fhempy/fhempy/pull/1145),
  [`d3e4819`](https://github.com/fhempy/fhempy/commit/d3e4819e57537dfffd470d92d7995c335c7ec260))

- **home_organizer**: Page gets the result of slow changes with get reply
  ([#1145](https://github.com/fhempy/fhempy/pull/1145),
  [`d3e4819`](https://github.com/fhempy/fhempy/commit/d3e4819e57537dfffd470d92d7995c335c7ec260))

- **home_organizer**: Show dummies which stand for a device in their room
  ([#1145](https://github.com/fhempy/fhempy/pull/1145),
  [`d3e4819`](https://github.com/fhempy/fhempy/commit/d3e4819e57537dfffd470d92d7995c335c7ec260))

- **peer_installer**: Bump asyncssh from 2.24.1 to 2.24.2
  ([#1119](https://github.com/fhempy/fhempy/pull/1119),
  [`46bb1d4`](https://github.com/fhempy/fhempy/commit/46bb1d4ad731877866ea5390d95a3f7588a59cdf))

- **readme**: Module count 80 after infrared and bose_soundtouch
  ([#1143](https://github.com/fhempy/fhempy/pull/1143),
  [`75f31d8`](https://github.com/fhempy/fhempy/commit/75f31d8019636300b1e65e62a6b9448a0b8a422e))

- **search**: 'alle Lichter aus', temperatures, module pages, German reading words
  ([#1144](https://github.com/fhempy/fhempy/pull/1144),
  [`9aa2ec2`](https://github.com/fhempy/fhempy/commit/9aa2ec25cfe2e919d5053d5d50198c205f7d7fcc))

- **search**: No '???' state badge ([#1144](https://github.com/fhempy/fhempy/pull/1144),
  [`9aa2ec2`](https://github.com/fhempy/fhempy/commit/9aa2ec25cfe2e919d5053d5d50198c205f7d7fcc))

- **search**: Results show only rooms of the home, icons per device kind
  ([#1144](https://github.com/fhempy/fhempy/pull/1144),
  [`9aa2ec2`](https://github.com/fhempy/fhempy/commit/9aa2ec25cfe2e919d5053d5d50198c205f7d7fcc))

### Features

- **bose_soundtouch**: Bose SoundTouch without the Bose cloud, BOSEST compatible
  ([#1138](https://github.com/fhempy/fhempy/pull/1138),
  [`3c20706`](https://github.com/fhempy/fhempy/commit/3c2070681945210f5fd810cecaaca40e9f1f3b27))

- **doctor**: Health check for FHEM in plain language
  ([#1147](https://github.com/fhempy/fhempy/pull/1147),
  [`89cc408`](https://github.com/fhempy/fhempy/commit/89cc408af35601b9512b5e5b448d67e7a877cde7))

- **doif_editor**: Code editor for power users ([#1146](https://github.com/fhempy/fhempy/pull/1146),
  [`648f116`](https://github.com/fhempy/fhempy/commit/648f1164bb123813b12ab221fe5fa83156e85684))

- **doif_editor**: Room triggers for whole rooms
  ([#1140](https://github.com/fhempy/fhempy/pull/1140),
  [`8705525`](https://github.com/fhempy/fhempy/commit/87055258b43d3fe176fa120388435d567ab790d0))

- **home_organizer**: Rooms of the home kept apart from technical groups
  ([#1145](https://github.com/fhempy/fhempy/pull/1145),
  [`d3e4819`](https://github.com/fhempy/fhempy/commit/d3e4819e57537dfffd470d92d7995c335c7ec260))

- **infrared**: Infrared and 433 MHz remotes via ESPHome IR/RF proxies
  ([#1141](https://github.com/fhempy/fhempy/pull/1141),
  [`0806b79`](https://github.com/fhempy/fhempy/commit/0806b7922aefd651fd205af60280f356dcb41c67))

- **infrared**: New module for infrared and 433 MHz remotes via ESPHome IR/RF proxies
  ([#1141](https://github.com/fhempy/fhempy/pull/1141),
  [`0806b79`](https://github.com/fhempy/fhempy/commit/0806b7922aefd651fd205af60280f356dcb41c67))

- **search**: One search box for everything in FHEM (Ctrl+K)
  ([#1144](https://github.com/fhempy/fhempy/pull/1144),
  [`9aa2ec2`](https://github.com/fhempy/fhempy/commit/9aa2ec25cfe2e919d5053d5d50198c205f7d7fcc))

- **timeline**: Who switched it - action history with cause
  ([#1142](https://github.com/fhempy/fhempy/pull/1142),
  [`789aaf1`](https://github.com/fhempy/fhempy/commit/789aaf1e9f2d00dd57ef2549118580a4f5c81087))

### Testing

- **home_organizer**: Helper dummy without kind
  ([#1145](https://github.com/fhempy/fhempy/pull/1145),
  [`d3e4819`](https://github.com/fhempy/fhempy/commit/d3e4819e57537dfffd470d92d7995c335c7ec260))


## v2.26.9 (2026-12-05)

### Features

- **matter**: Power_on_state setting for power-on behaviour (#1134)
  ([#1135](https://github.com/fhempy/fhempy/pull/1135),
  [`d300dfc`](https://github.com/fhempy/fhempy/commit/d300dfc4da5aedb9d81aa3ac4dfad9d9265859c8))


## v2.26.8 (2026-12-03)

### Bug Fixes

- **fusionsolar**: Read load and grid power from energy balance
  ([#1131](https://github.com/fhempy/fhempy/pull/1131),
  [`e9dfce8`](https://github.com/fhempy/fhempy/commit/e9dfce84c2cc0a187ef59b0a3d7cda12b2591d4f))

### Features

- **fusionsolar**: Energy totals, battery mode and status readings
  ([#1132](https://github.com/fhempy/fhempy/pull/1132),
  [`95d61d6`](https://github.com/fhempy/fhempy/commit/95d61d6ed4eff4f4a6eeb77d53a55a6d1b91f164))


## v2.26.7 (2026-12-02)

### Bug Fixes

- **habits**: No switch off suggestions when motion is reported in the same room
  ([#1129](https://github.com/fhempy/fhempy/pull/1129),
  [`0fb0a47`](https://github.com/fhempy/fhempy/commit/0fb0a479eafad83cda9075d49fcd21e5529e6ff3))


## v2.26.6 (2026-12-02)

### Features

- **habits**: Edit suggestions in the automations editor before accepting
  ([#1128](https://github.com/fhempy/fhempy/pull/1128),
  [`ff001d8`](https://github.com/fhempy/fhempy/commit/ff001d89cbb436c9c687514d9a71576bd2ca5129))


## v2.26.5 (2026-12-01)

### Bug Fixes

- **habits**: Devices which follow others by themselves are no habit
  ([#1125](https://github.com/fhempy/fhempy/pull/1125),
  [`902ddf2`](https://github.com/fhempy/fhempy/commit/902ddf2a63c8e14f675eb0c3f8ff5bad7c35d418))

- **habits**: Get candidates answers before FHEM stops waiting
  ([#1124](https://github.com/fhempy/fhempy/pull/1124),
  [`b172658`](https://github.com/fhempy/fhempy/commit/b172658fba0062f29a18438a34881f75f5a11d04))

### Features

- **doif_editor**: Device picker uses the full inspector height
  ([#1126](https://github.com/fhempy/fhempy/pull/1126),
  [`2b4ee0a`](https://github.com/fhempy/fhempy/commit/2b4ee0a68a67f4323e85158ef9c651841322240a))

- **doif_editor**: Nested conditions shown and edited as simple options
  ([#1127](https://github.com/fhempy/fhempy/pull/1127),
  [`b81153f`](https://github.com/fhempy/fhempy/commit/b81153f24ad55c798b3b23bbea6d2338441802c0))

- **doif_editor**: Reading calculations and comparisons as blocks
  ([#1123](https://github.com/fhempy/fhempy/pull/1123),
  [`c337022`](https://github.com/fhempy/fhempy/commit/c33702223eb0cf7ab2c4d56325f4a57849c1fb07))


## v2.26.4 (2026-12-01)

### Features

- **doif_editor**: Full width, zoomable relation map, Health check tab
  ([#1122](https://github.com/fhempy/fhempy/pull/1122),
  [`8d34c7d`](https://github.com/fhempy/fhempy/commit/8d34c7d1499c405145ae744918132d3f5a1ca7f5))


## v2.26.3 (2026-11-30)

### Bug Fixes

- **doif_editor**: New automation in the Automations room left the page
  ([#1116](https://github.com/fhempy/fhempy/pull/1116),
  [`32cfb6f`](https://github.com/fhempy/fhempy/commit/32cfb6f458d2e94edda5e7bc19b34d626f79f4ca))


## v2.26.2 (2026-11-30)

### Features

- **doif_editor**: Automations room opens the editor page
  ([#1115](https://github.com/fhempy/fhempy/pull/1115),
  [`ce154b0`](https://github.com/fhempy/fhempy/commit/ce154b080bc578d9255fc5c6925521a21e404236))


## v2.26.1 (2026-11-30)

### Bug Fixes

- **doif_editor**: Device list empty in large setups
  ([#1113](https://github.com/fhempy/fhempy/pull/1113),
  [`734d439`](https://github.com/fhempy/fhempy/commit/734d439e0fb788887546c2b112cb38d21ae65c8a))

### Features

- **doif_editor**: Automations page loads like the timeline
  ([#1114](https://github.com/fhempy/fhempy/pull/1114),
  [`3b60433`](https://github.com/fhempy/fhempy/commit/3b6043370ee97cea347dc3a7b816bb86da0054fc))


## v2.26.0 (2026-11-30)

### Features

- **doif_editor**: Automations editor, full page with drag and drop and recipes
  ([#1112](https://github.com/fhempy/fhempy/pull/1112),
  [`999ba78`](https://github.com/fhempy/fhempy/commit/999ba78266f4163b6645df98345c9503d0355cdd))

- **doif_editor**: Full page Automations editor with drag and drop and recipes
  ([#1112](https://github.com/fhempy/fhempy/pull/1112),
  [`999ba78`](https://github.com/fhempy/fhempy/commit/999ba78266f4163b6645df98345c9503d0355cdd))


## v2.25.6 (2026-11-30)

### Bug Fixes

- **habits**: Linked values only when chance cannot explain them, no dates as values
  ([#1110](https://github.com/fhempy/fhempy/pull/1110),
  [`2b7a93b`](https://github.com/fhempy/fhempy/commit/2b7a93be74d9dc070be918e915a41263ee9d3b77))

### Features

- **habits**: Leaving a room teaches no motion for N minutes, then off
  ([#1111](https://github.com/fhempy/fhempy/pull/1111),
  [`0220122`](https://github.com/fhempy/fhempy/commit/0220122c723c644db672a7532c7d5daf41e0815d))


## v2.25.5 (2026-11-30)

### Bug Fixes

- **habits**: History import leaves out changes made by automations
  ([#1108](https://github.com/fhempy/fhempy/pull/1108),
  [`02717ab`](https://github.com/fhempy/fhempy/commit/02717ab391a49cbf9faccce9a5dea35aec7082af))

- **habits**: Logs and gateways reporting actions are no triggers
  ([#1109](https://github.com/fhempy/fhempy/pull/1109),
  [`b879c3f`](https://github.com/fhempy/fhempy/commit/b879c3fd3f5b9509b33c2c07ae8f794737a67abf))


## v2.25.4 (2026-11-30)

### Bug Fixes

- **habits**: History import reads the timeline with its index
  ([#1107](https://github.com/fhempy/fhempy/pull/1107),
  [`4bd1f59`](https://github.com/fhempy/fhempy/commit/4bd1f598b4e6ff8f64cfda3fb6edfd6e2dc3fef1))


## v2.25.3 (2026-11-30)

### Bug Fixes

- **esphome_ble_proxy**: Bump habluetooth from 7.1.2 to 7.2.0
  ([#1098](https://github.com/fhempy/fhempy/pull/1098),
  [`69a1651`](https://github.com/fhempy/fhempy/commit/69a16518867637f332a875f391fc04357f0c6c96))

- **googlecast**: Bump yt-dlp from 2026.10.26 to 2026.11.23
  ([#1094](https://github.com/fhempy/fhempy/pull/1094),
  [`48ca26a`](https://github.com/fhempy/fhempy/commit/48ca26ac4b5e9d126b0341595b5fecd3c71357fe))

- **gree_climate**: Bump greeclimate from 4.3.0 to 4.3.2
  ([#1097](https://github.com/fhempy/fhempy/pull/1097),
  [`981bf24`](https://github.com/fhempy/fhempy/commit/981bf2466de4fe7b947a8744a212d54e5fa7df8d))

- **habits**: Get candidates and get rule don't block FHEM
  ([#1104](https://github.com/fhempy/fhempy/pull/1104),
  [`e3d928c`](https://github.com/fhempy/fhempy/commit/e3d928cc6e360f90df4013baba14bf15415d3b12))

- **habits**: Progress of the history import with percent and time left
  ([#1105](https://github.com/fhempy/fhempy/pull/1105),
  [`b9b185e`](https://github.com/fhempy/fhempy/commit/b9b185e32cefebb2ff682771c7bc4f6d1d41fc51))

- **object_detection**: Bump ai-edge-litert from 2.4.0 to 2.4.1
  ([#1096](https://github.com/fhempy/fhempy/pull/1096),
  [`4133f27`](https://github.com/fhempy/fhempy/commit/4133f27aa0b721219c33fdfe99de85192f9b2315))

- **tuya**: Bump tinytuya from 1.20.0 to 1.21.1
  ([#1095](https://github.com/fhempy/fhempy/pull/1095),
  [`e9e37c9`](https://github.com/fhempy/fhempy/commit/e9e37c972432f573d274ff77ea269beebd3f38c8))

### Features

- **dashboard**: Tiles can show the state like FHEMWEB
  ([#1106](https://github.com/fhempy/fhempy/pull/1106),
  [`6360c56`](https://github.com/fhempy/fhempy/commit/6360c56d3a048fc7f30cb992dc535f2d5f7adf00))

- **habits**: Habits which depend on many values get a model over all values
  ([#1093](https://github.com/fhempy/fhempy/pull/1093),
  [`acdf2f4`](https://github.com/fhempy/fhempy/commit/acdf2f406c82777f3014c76730ef9754b1348c61))

- **habits**: Scenes which switch many devices at once are no habits
  ([#1101](https://github.com/fhempy/fhempy/pull/1101),
  [`a63ce52`](https://github.com/fhempy/fhempy/commit/a63ce5237629c2129cf91e28b5c11cecedec2fca))

- **habits**: Start with the history FHEM already logged
  ([#1102](https://github.com/fhempy/fhempy/pull/1102),
  [`8f6b8f8`](https://github.com/fhempy/fhempy/commit/8f6b8f8a4d69e3450fa4c2c29b297fef740a058b))

- **habits**: The same device twice is recognised and learned once
  ([#1100](https://github.com/fhempy/fhempy/pull/1100),
  [`522f20a`](https://github.com/fhempy/fhempy/commit/522f20a42355b582b528880e12493e7cb12808b2))

- **tuya_smartlife**: Connect automatically after scanning the QR code
  ([#1099](https://github.com/fhempy/fhempy/pull/1099),
  [`328ac2b`](https://github.com/fhempy/fhempy/commit/328ac2b3987ecb5333748a813384fdf48ac9e058))


## v2.25.2 (2026-11-29)

### Bug Fixes

- **BindingsIo**: Umlauts are not encoded twice when FHEM data contains characters
  ([#1091](https://github.com/fhempy/fhempy/pull/1091),
  [`641f36b`](https://github.com/fhempy/fhempy/commit/641f36b7490660787b9155ec0439d49947263de6))

- **googlecast**: Cast devices are found again after delete or defmod
  ([#1092](https://github.com/fhempy/fhempy/pull/1092),
  [`ea906b0`](https://github.com/fhempy/fhempy/commit/ea906b02958c5d4244462458fe11957e7339e3ce))


## v2.25.1 (2026-11-29)

### Bug Fixes

- **habits**: Show user actions right away, automations of other devices don't hide wall switches
  ([#1090](https://github.com/fhempy/fhempy/pull/1090),
  [`5dc3610`](https://github.com/fhempy/fhempy/commit/5dc3610a42aba994f63242e6432099f15adb8a1a))


## v2.25.0 (2026-11-29)

### Bug Fixes

- **core**: Child processes always stop together with fhempy
  ([#1086](https://github.com/fhempy/fhempy/pull/1086),
  [`0fe090e`](https://github.com/fhempy/fhempy/commit/0fe090e423cc99133356edf0fcb30dac98f3c9bd))

- **tuya_smartlife**: Apply Tuya product scale to integer values
  ([#1089](https://github.com/fhempy/fhempy/pull/1089),
  [`0d30729`](https://github.com/fhempy/fhempy/commit/0d30729b4a5ac03196b605d72568dfe4f5d1b935))

### Features

- **dashboard**: Calendar range per tablet (today, 3, 7 or 14 days)
  ([#1083](https://github.com/fhempy/fhempy/pull/1083),
  [`412c8d9`](https://github.com/fhempy/fhempy/commit/412c8d9328848693992afee14c45cb55f0207a71))

- **dashboard**: Christmas mode for decoration ([#1085](https://github.com/fhempy/fhempy/pull/1085),
  [`cda707a`](https://github.com/fhempy/fhempy/commit/cda707a119a5f2436aeb70383d7b9f53d76d4e33))

- **dashboard**: Design the home page freely, live cameras in a column
  ([#1082](https://github.com/fhempy/fhempy/pull/1082),
  [`f29f22d`](https://github.com/fhempy/fhempy/commit/f29f22d1c15afd1bae86e3a567d3b4c54e58149c))

- **dashboard**: Tilt the slats of venetian blinds
  ([#1084](https://github.com/fhempy/fhempy/pull/1084),
  [`90b713e`](https://github.com/fhempy/fhempy/commit/90b713ec90271047dd7e3a01462ee6c989809cdd))

- **habits**: Learn what users switch by hand and suggest it as automation
  ([#1087](https://github.com/fhempy/fhempy/pull/1087),
  [`e9d7476`](https://github.com/fhempy/fhempy/commit/e9d7476950883936a48b16efb4d90e182261bc38))


## v2.24.10 (2026-11-28)

### Bug Fixes

- **core**: Don't drop set and get commands while fhempy or the device is starting
  ([#1077](https://github.com/fhempy/fhempy/pull/1077),
  [`956f0bd`](https://github.com/fhempy/fhempy/commit/956f0bdb8ca3184530c8dfdac8b65e8d767d13fb))

- **fusionsolar**: Log in again right away when the session expires
  ([#1078](https://github.com/fhempy/fhempy/pull/1078),
  [`0cebbb4`](https://github.com/fhempy/fhempy/commit/0cebbb451811e6a227df27bf8a7bb2af3410e718))

- **googlecast,dlna_dmr,piclock**: Speak text with spaces without quotes
  ([#1076](https://github.com/fhempy/fhempy/pull/1076),
  [`c84512a`](https://github.com/fhempy/fhempy/commit/c84512a51724c045575a4e531368d92f89b901b2))

- **timeline**: Load the timeline right after the start of fhempy
  ([#1074](https://github.com/fhempy/fhempy/pull/1074),
  [`ed96c4d`](https://github.com/fhempy/fhempy/commit/ed96c4dd2e4074d9b5a0961441ea3fdf9ad90f46))

- **tuya**: Don't fail define when the Tuya cloud resets the connection
  ([#1080](https://github.com/fhempy/fhempy/pull/1080),
  [`a4c21bb`](https://github.com/fhempy/fhempy/commit/a4c21bb61607a675e12d4264b5c8a34c8c7c9db7))

- **tuya_cloud,meross,volvo,spotify**: Retry the cloud login when the internet isn't there yet
  ([#1075](https://github.com/fhempy/fhempy/pull/1075),
  [`8a4ecf7`](https://github.com/fhempy/fhempy/commit/8a4ecf7fed33f0a083d016e828dd3e7a3e8b7ee0))

- **workers**: Restart backoff, broken wheels and piwheels on 64-bit
  ([#1079](https://github.com/fhempy/fhempy/pull/1079),
  [`343c00b`](https://github.com/fhempy/fhempy/commit/343c00b02eaa836ad3712bc0d8ec8edfcd98ff65))

### Features

- **core**: Support Python 3.15 ([#1081](https://github.com/fhempy/fhempy/pull/1081),
  [`0011a9e`](https://github.com/fhempy/fhempy/commit/0011a9e671daa3474c7f9e19de311fcd042f3ba1))


## v2.24.9 (2026-11-27)

### Bug Fixes

- **dashboard**: Washer at 0 W is done after 1 min, show pause instead of time left
  ([#1072](https://github.com/fhempy/fhempy/pull/1072),
  [`d6b683f`](https://github.com/fhempy/fhempy/commit/d6b683f6b34d58b3e0c606ba5aae5df398783938))

- **deps**: Bump packaging from 26.3 to 26.4 ([#1068](https://github.com/fhempy/fhempy/pull/1068),
  [`7aa07a4`](https://github.com/fhempy/fhempy/commit/7aa07a4db94df0634229ba47b27aac2f0b9db37d))

- **huawei_modbus**: Update huawei-solar to 3.2.3
  ([#1064](https://github.com/fhempy/fhempy/pull/1064),
  [`df649c0`](https://github.com/fhempy/fhempy/commit/df649c0eb3e42092db41cf04a8162ae3c34cdc85))

- **huawei_modbus**: Update huawei-solar to 3.2.4
  ([#1066](https://github.com/fhempy/fhempy/pull/1066),
  [`7fc08a5`](https://github.com/fhempy/fhempy/commit/7fc08a5b8c824f171ecc2ac2294aefecbed28226))

- **object_detection**: Update ai-edge-litert to 2.4.0
  ([#1069](https://github.com/fhempy/fhempy/pull/1069),
  [`6616daa`](https://github.com/fhempy/fhempy/commit/6616daad7274c3498284c038a0865fde24c77777))

- **object_detection**: Update opencv-python-headless to 5.1.0.95
  ([#1062](https://github.com/fhempy/fhempy/pull/1062),
  [`031591d`](https://github.com/fhempy/fhempy/commit/031591d4298e155d926c7e54e47964dabd386172))

- **spotify_connect_player**: Update playwright to 1.65.2
  ([#1065](https://github.com/fhempy/fhempy/pull/1065),
  [`488fd00`](https://github.com/fhempy/fhempy/commit/488fd00d19dc9a4dd56af88a7628d8de511a5839))

- **volvo**: Update volvocarsapi to 0.6.0 ([#1063](https://github.com/fhempy/fhempy/pull/1063),
  [`bc4509c`](https://github.com/fhempy/fhempy/commit/bc4509c9b24a8db8842aab8a226d74b4adbe778f))

### Build System

- **deps-dev**: Bump pytest-asyncio from 1.4.1.post1 to 1.5.0
  ([#1060](https://github.com/fhempy/fhempy/pull/1060),
  [`5d4872d`](https://github.com/fhempy/fhempy/commit/5d4872dcda8f57bea8a3d3b3c3cabb4ece132127))

- **deps-dev**: Bump pytest-env from 1.8.5 to 1.8.7
  ([#1061](https://github.com/fhempy/fhempy/pull/1061),
  [`e20b2d6`](https://github.com/fhempy/fhempy/commit/e20b2d6aa7f7f22684b0f68b564dac5856a7298d))

- **deps-dev**: Bump pytest-env from 1.8.7 to 1.8.8
  ([#1067](https://github.com/fhempy/fhempy/pull/1067),
  [`a4b00b8`](https://github.com/fhempy/fhempy/commit/a4b00b840d6dd3420df9f1cf84d641f4a2c192a5))

### Features

- **timeline**: Hidden events easy to find, sorted by noisiest reading
  ([#1073](https://github.com/fhempy/fhempy/pull/1073),
  [`577f5bc`](https://github.com/fhempy/fhempy/commit/577f5bc47a024f6ca2ec318169a4569ab699a392))


## v2.24.8 (2026-11-25)

### Bug Fixes

- **ci**: Pin third-party actions in fhem_test.yml by full commit SHA
  ([#1057](https://github.com/fhempy/fhempy/pull/1057),
  [`c48b96f`](https://github.com/fhempy/fhempy/commit/c48b96fcc608ee2e821f793c0515b82bee5fd8e6))

- **ci**: Update tox to 4.67.16 and tox-gh-actions to 3.5.1
  ([#1056](https://github.com/fhempy/fhempy/pull/1056),
  [`a6c7bc8`](https://github.com/fhempy/fhempy/commit/a6c7bc829a342e8d5cb78a0528bc61a167872473))

- **dashboard**: Reduce cognitive complexity of tile_state, build and command
  ([#1059](https://github.com/fhempy/fhempy/pull/1059),
  [`edadfd2`](https://github.com/fhempy/fhempy/commit/edadfd252e4b98f7c0998e80952ccb2816a53db5))

- **deps**: Bump fhem/setup-fhem from 1.0.1 to 1.0.2
  ([#829](https://github.com/fhempy/fhempy/pull/829),
  [`22d6cc6`](https://github.com/fhempy/fhempy/commit/22d6cc68ae9d08417d926824a61a2e088bc9365d))

- **deps**: Bump shogo82148/actions-setup-perl from 1.44.3 to 1.44.4
  ([#828](https://github.com/fhempy/fhempy/pull/828),
  [`112a8a1`](https://github.com/fhempy/fhempy/commit/112a8a10b690bd68cdd2c77c5982d46c0c6038c0))

- **deps-dev**: Bump graphql-core from 3.3.0 to 3.3.1
  ([#843](https://github.com/fhempy/fhempy/pull/843),
  [`bcc2815`](https://github.com/fhempy/fhempy/commit/bcc2815c95a263b237562296b87040ac86810ad0))

- **deps-dev**: Bump pyasn1 from 0.6.4 to 0.6.5 ([#842](https://github.com/fhempy/fhempy/pull/842),
  [`07c0b06`](https://github.com/fhempy/fhempy/commit/07c0b06b2e2677967b76ca8fff5c25fd88c8dd96))

- **esphome**: Update ESPHome Device Builder to 1.28.1
  ([#1055](https://github.com/fhempy/fhempy/pull/1055),
  [`3a71c0f`](https://github.com/fhempy/fhempy/commit/3a71c0f3b289af6cb0fc6ae39db030402ad847cd))

- **gree_climate**: Update greeclimate to 4.3.0
  ([#1054](https://github.com/fhempy/fhempy/pull/1054),
  [`31df971`](https://github.com/fhempy/fhempy/commit/31df971d06e07ad412b51379a60d33167b2f5f4b))

- **heating_control**: SonarCloud findings (regex, complexity, JS/CSS)
  ([#1058](https://github.com/fhempy/fhempy/pull/1058),
  [`dc9ecfc`](https://github.com/fhempy/fhempy/commit/dc9ecfc5636283035a65a41e3cf0c1970c3bdc13))

- **tibber**: Test the setup without the live Tibber demo API
  ([#1053](https://github.com/fhempy/fhempy/pull/1053),
  [`2c5f23a`](https://github.com/fhempy/fhempy/commit/2c5f23ad5e888763a605ca015be95146e0207448))

### Build System

- **deps**: Bump fhem/fhem-controls-actions from 4.0.2 to 4.0.3
  ([#1012](https://github.com/fhempy/fhempy/pull/1012),
  [`5e4ddaa`](https://github.com/fhempy/fhempy/commit/5e4ddaab9c8b70f95e4d13e33b0cf15be12a29c3))

- **deps-dev**: Bump soupsieve from 3.0.3 to 4.0 ([#932](https://github.com/fhempy/fhempy/pull/932),
  [`ec8dab5`](https://github.com/fhempy/fhempy/commit/ec8dab5fe5433149800dbf7862c718d6174cfc5e))

- **deps-dev**: Bump starlette from 0.52.1 to 1.3.1
  ([#1039](https://github.com/fhempy/fhempy/pull/1039),
  [`b18b1b8`](https://github.com/fhempy/fhempy/commit/b18b1b8955a8a24dc3202ae8fdb5ae44e357722f))

### Features

- **heating_control**: Own temperature per time in the schedule, weekprofile format
  ([#1048](https://github.com/fhempy/fhempy/pull/1048),
  [`8b4a57e`](https://github.com/fhempy/fhempy/commit/8b4a57e80c0566fca822b165673cb7f128f65057))


## v2.24.7 (2026-11-24)

### Features

- **dashboard**: List rooms that heat right now first in the climate overview
  ([#1050](https://github.com/fhempy/fhempy/pull/1050),
  [`6b90798`](https://github.com/fhempy/fhempy/commit/6b90798949f286fb35f1bdb55fa906bc5ed845b5))

- **dashboard**: Show power, voltage, current and energy of Tasmota plugs
  ([#1052](https://github.com/fhempy/fhempy/pull/1052),
  [`4c7271f`](https://github.com/fhempy/fhempy/commit/4c7271f9a12b7196e284288db0743a588cd9e14f))


## v2.24.6 (2026-11-24)

### Bug Fixes

- **dashboard**: Show blinds open or closed like the device says
  ([#1049](https://github.com/fhempy/fhempy/pull/1049),
  [`ccd886e`](https://github.com/fhempy/fhempy/commit/ccd886e4a042cfd25dc2743afff5240120afa18f))


## v2.24.5 (2026-11-24)

### Features

- **heating_control**: Show unreachable thermostats and low batteries
  ([#1047](https://github.com/fhempy/fhempy/pull/1047),
  [`f2bd632`](https://github.com/fhempy/fhempy/commit/f2bd632548b86fcb5e296eb61419a025c455b806))


## v2.24.4 (2026-11-24)

### Features

- **dashboard**: Good night and leaving home arm the alarm system
  ([#1043](https://github.com/fhempy/fhempy/pull/1043),
  [`6bdc9d2`](https://github.com/fhempy/fhempy/commit/6bdc9d22b074b60f8bae8a4d7291cce9983f0b62))

- **dashboard**: Good night and leaving home lock the locks
  ([#1044](https://github.com/fhempy/fhempy/pull/1044),
  [`60e21f4`](https://github.com/fhempy/fhempy/commit/60e21f48044241262225732f1aa9ec674fec74aa))

- **dashboard**: Good night and leaving home switch off fans
  ([#1042](https://github.com/fhempy/fhempy/pull/1042),
  [`8444a16`](https://github.com/fhempy/fhempy/commit/8444a1623be98f8978dd1bad9bd2530935b91e5b))

- **dashboard**: Leaving home offers to close the blinds when it gets hot
  ([#1046](https://github.com/fhempy/fhempy/pull/1046),
  [`591d8ee`](https://github.com/fhempy/fhempy/commit/591d8ee87b25292ecb51ea153787c3f7190a3066))

- **dashboard**: Leaving home offers to start robot vacuums
  ([#1045](https://github.com/fhempy/fhempy/pull/1045),
  [`499a175`](https://github.com/fhempy/fhempy/commit/499a1758798040ff149ea3942592f9b21a740d1e))


## v2.24.3 (2026-11-24)

### Bug Fixes

- **heating_control**: Room cards in the setup assistant, own room shows only the page
  ([#1040](https://github.com/fhempy/fhempy/pull/1040),
  [`fda44e9`](https://github.com/fhempy/fhempy/commit/fda44e9568fb5380b627134220b5a3549ac0b9f7))

### Features

- **dashboard**: Good night and leaving home switch off music players and TVs
  ([#1041](https://github.com/fhempy/fhempy/pull/1041),
  [`12ca037`](https://github.com/fhempy/fhempy/commit/12ca0372c74d2960447554144d9de8245005765c))


## v2.24.2 (2026-11-24)

### Features

- **heating_control**: Setup assistant, no control before the start, room of its own
  ([#1038](https://github.com/fhempy/fhempy/pull/1038),
  [`e9f2658`](https://github.com/fhempy/fhempy/commit/e9f2658992bc9318b36a233c41695fe7b1bbecfb))


## v2.24.1 (2026-11-23)

### Bug Fixes

- **heating_control**: Detail page loads again ([#1037](https://github.com/fhempy/fhempy/pull/1037),
  [`14ca06d`](https://github.com/fhempy/fhempy/commit/14ca06d3e25ac15beec989bf4c04266e61790a85))


## v2.24.0 (2026-11-23)

### Bug Fixes

- **autodiscovery**: Never offer fhempy's own Matter bridge
  ([#1033](https://github.com/fhempy/fhempy/pull/1033),
  [`a3900c5`](https://github.com/fhempy/fhempy/commit/a3900c5c0c21550f8a2388b291f71038f93c1b60))

### Features

- **autodiscovery**: Open button for the created device
  ([#1034](https://github.com/fhempy/fhempy/pull/1034),
  [`65359da`](https://github.com/fhempy/fhempy/commit/65359daaa468e85c0f819420dbeef74632919195))

- **ble_monitor**: Offer all supported devices with meaningful names, alias and correct state
  ([#1032](https://github.com/fhempy/fhempy/pull/1032),
  [`2511371`](https://github.com/fhempy/fhempy/commit/25113713118176c42ba01e70ad66d4a96100706e))

- **dashboard**: Big full screen message when an appliance is done
  ([#1036](https://github.com/fhempy/fhempy/pull/1036),
  [`4d26e5e`](https://github.com/fhempy/fhempy/commit/4d26e5e72cc29af55ab650c1ceb914c486f05edd))

- **dashboard**: Leave home and good night list what goes off first and start by themselves after
  60s ([#1031](https://github.com/fhempy/fhempy/pull/1031),
  [`54b9587`](https://github.com/fhempy/fhempy/commit/54b9587056d15babcdf3716dfccc08a6ea894532))

- **heating_control**: Heating control for mixer, pump and room thermostats
  ([#1035](https://github.com/fhempy/fhempy/pull/1035),
  [`22c9ccb`](https://github.com/fhempy/fhempy/commit/22c9ccb3d4ffad35eac6af4b29bfb3c6119352be))


## v2.23.3 (2026-11-22)

### Bug Fixes

- **core**: Full garbage check only after removed devices, not daily
  ([#1028](https://github.com/fhempy/fhempy/pull/1028),
  [`a842227`](https://github.com/fhempy/fhempy/commit/a842227f04ec4b795d31f1eb6ab6700c04fa58e3))

- **dashboard**: No switch for measure-only plugs, power shown large
  ([#1029](https://github.com/fhempy/fhempy/pull/1029),
  [`b981d99`](https://github.com/fhempy/fhempy/commit/b981d993b6897199b06846edfa8033380464a8fa))

- **remote_access**: Restart Funnel after a change of the hostname
  ([#1025](https://github.com/fhempy/fhempy/pull/1025),
  [`8f86a9f`](https://github.com/fhempy/fhempy/commit/8f86a9f39f40d3a2161db1228257dafb7e53bc39))

- **wireguard**: DynDNS name instead of the IP while ddnssde is updating
  ([#1022](https://github.com/fhempy/fhempy/pull/1022),
  [`1272851`](https://github.com/fhempy/fhempy/commit/12728511f3e916c99c80cc92743cb7df51485dd4))

### Features

- **autodiscovery**: Start Zigbee2MQTT pairing while it is running
  ([#1026](https://github.com/fhempy/fhempy/pull/1026),
  [`829a378`](https://github.com/fhempy/fhempy/commit/829a37882834a8e491da58fc0a3b33d58cdd3d66))

- **dashboard**: Appliance end within 30 s, learned programs predict the end
  ([#1030](https://github.com/fhempy/fhempy/pull/1030),
  [`12c8d11`](https://github.com/fhempy/fhempy/commit/12c8d11a3a693e15a2f8a4717a05c33908d842aa))


## v2.23.2 (2026-11-21)

### Bug Fixes

- **autodiscovery**: Find existing devices with umlauts in their definition
  ([#1023](https://github.com/fhempy/fhempy/pull/1023),
  [`b7a82be`](https://github.com/fhempy/fhempy/commit/b7a82be9d055382e9c67e5e7ab06ff0baeea3979))

- **remote_access**: Only the own password opens the remote FHEMWEB
  ([#1024](https://github.com/fhempy/fhempy/pull/1024),
  [`602fd2d`](https://github.com/fhempy/fhempy/commit/602fd2de3225f31571c6c2c3d2342c7997e8d4ce))


## v2.23.1 (2026-11-21)

### Bug Fixes

- **ble_monitor**: Advertisements with many merged BlueZ entries no longer fail
  ([#1021](https://github.com/fhempy/fhempy/pull/1021),
  [`dad59f9`](https://github.com/fhempy/fhempy/commit/dad59f91c48901a1c11e3aec8c37da4483ee9757))

- **remote_access**: Retry the start when FHEM or FHEMWEB don't answer yet
  ([#1019](https://github.com/fhempy/fhempy/pull/1019),
  [`93410fc`](https://github.com/fhempy/fhempy/commit/93410fc55470e15f0115ac014bac879db601db37))


## v2.23.0 (2026-11-20)

### Features

- **chefbbq**: CHEFBBQ BBQ thermometer, fixed Bluetooth adapter without own scan
  ([#1018](https://github.com/fhempy/fhempy/pull/1018),
  [`5b732d8`](https://github.com/fhempy/fhempy/commit/5b732d819411f6c68ae07feb61b4e060f09dcfd8))

- **wireguard**: Setup terminal with fixed size and highlighted commands
  ([#1016](https://github.com/fhempy/fhempy/pull/1016),
  [`c2ac42a`](https://github.com/fhempy/fhempy/commit/c2ac42aa27534493b9c4af365998bbd895af929e))


## v2.22.4 (2026-11-20)

### Bug Fixes

- **core**: Slow FHEM replies right after connecting are warnings
  ([#1015](https://github.com/fhempy/fhempy/pull/1015),
  [`28ccb9a`](https://github.com/fhempy/fhempy/commit/28ccb9a765da8c760226d9bd3111268e3961a1a9))

- **matter**: Attribute server_log_level for the Matter server log
  ([#1013](https://github.com/fhempy/fhempy/pull/1013),
  [`397f032`](https://github.com/fhempy/fhempy/commit/397f03291ba2622caab95826323c9135804afacd))

- **zigbee2mqtt**: Always reinstall node_modules on update
  ([#1010](https://github.com/fhempy/fhempy/pull/1010),
  [`fdcd7db`](https://github.com/fhempy/fhempy/commit/fdcd7db46570e509e0308e0db9cf280e10d1a20a))

### Features

- **wireguard**: Internet only access for devices and sites
  ([#1011](https://github.com/fhempy/fhempy/pull/1011),
  [`9bd243d`](https://github.com/fhempy/fhempy/commit/9bd243d6bd4173fb2ae60dac5483c04163641eee))


## v2.22.3 (2026-11-19)

### Features

- **wireguard**: Device table with live speed and total of all devices
  ([#1009](https://github.com/fhempy/fhempy/pull/1009),
  [`967504c`](https://github.com/fhempy/fhempy/commit/967504ce80dd804a30b760c88319a8037e8bd1f4))

- **wireguard**: Setup popup, guided site form, site network detected
  ([#1008](https://github.com/fhempy/fhempy/pull/1008),
  [`ae63e58`](https://github.com/fhempy/fhempy/commit/ae63e587d33bd4180ba3cc586a6b7d1d236d4ffc))


## v2.22.2 (2026-11-19)

### Features

- **wireguard**: Internet through home for every device with the site Pi as gateway
  ([#1007](https://github.com/fhempy/fhempy/pull/1007),
  [`ae63692`](https://github.com/fhempy/fhempy/commit/ae63692c47151d4a93314cd16b2d3691de81a7b8))


## v2.22.1 (2026-11-19)

### Documentation

- **readme**: Add missing modules and fix module count
  ([#1003](https://github.com/fhempy/fhempy/pull/1003),
  [`cb87761`](https://github.com/fhempy/fhempy/commit/cb87761e49f11de57d880dc2ef7069fb6f27efce))

### Features

- **wireguard**: Forms for devices and sites, SSH port
  ([#1004](https://github.com/fhempy/fhempy/pull/1004),
  [`aae4c36`](https://github.com/fhempy/fhempy/commit/aae4c363268ed900fdc8bf08d59c650982373c1d))

- **wireguard**: Internet_only mode for sites with the same network
  ([#1005](https://github.com/fhempy/fhempy/pull/1005),
  [`abba4dd`](https://github.com/fhempy/fhempy/commit/abba4ddbaea82ee88c69bac46232190f62b5eab4))

- **wireguard**: Live terminal view of the setup via SSH
  ([#1006](https://github.com/fhempy/fhempy/pull/1006),
  [`182383e`](https://github.com/fhempy/fhempy/commit/182383e5572e05c4a9b6eaddb7346176e9853250))


## v2.22.0 (2026-11-19)

### Bug Fixes

- **dashboard**: Detect power from cur_power and similar readings
  ([#1000](https://github.com/fhempy/fhempy/pull/1000),
  [`fe1ebb0`](https://github.com/fhempy/fhempy/commit/fe1ebb0e08783a0a9c5ee98ea5216cbbaf0a3de7))

### Features

- **wireguard**: Own VPN server into the home network
  ([#1002](https://github.com/fhempy/fhempy/pull/1002),
  [`2c198e4`](https://github.com/fhempy/fhempy/commit/2c198e4088d8dc4cd63bcedc94abad7c0baf6be7))


## v2.21.1 (2026-11-18)

### Bug Fixes

- **ble_fitness**: Cadence and speed no longer alternate between Cycling Power and Fitness Machine
  data ([#998](https://github.com/fhempy/fhempy/pull/998),
  [`d1fd79b`](https://github.com/fhempy/fhempy/commit/d1fd79bcc857e7b0f7d50adf32eb13eb07bf6605))

### Features

- Dashboard lines in "open and on" open the details
  ([#999](https://github.com/fhempy/fhempy/pull/999),
  [`2312ea3`](https://github.com/fhempy/fhempy/commit/2312ea3b906c9f5b6e07677e1790afb88c78bfec))


## v2.21.0 (2026-11-18)

### Bug Fixes

- Freeze startup objects for the garbage collector, show GC pauses in the loop watchdog
  ([#995](https://github.com/fhempy/fhempy/pull/995),
  [`eaeac16`](https://github.com/fhempy/fhempy/commit/eaeac1674f24907113db36caa0ec468db9e41f87))

### Features

- One shared Bluetooth scan, ble_monitor and miscale use the core scan
  ([#997](https://github.com/fhempy/fhempy/pull/997),
  [`3cfd0c0`](https://github.com/fhempy/fhempy/commit/3cfd0c0c42482bd4f828589c61ad20007600ed8a))

- **ble_fitness**: Heart rate straps, power meters and smart trainers via Bluetooth
  ([#996](https://github.com/fhempy/fhempy/pull/996),
  [`4ea1512`](https://github.com/fhempy/fhempy/commit/4ea151239710dd47b1518da18ee06b6fd8b99ed4))


## v2.20.2 (2026-11-18)

### Features

- Dashboard lists playing music in "open and on" ([#993](https://github.com/fhempy/fhempy/pull/993),
  [`6044d18`](https://github.com/fhempy/fhempy/commit/6044d1890f317aa300869cbde42e14083b0aa13c))


## v2.20.1 (2026-11-18)

### Bug Fixes

- Dashboard names devices in several rooms by a room the tablet shows
  ([#992](https://github.com/fhempy/fhempy/pull/992),
  [`976de27`](https://github.com/fhempy/fhempy/commit/976de27276e9b39f910690658f014d0701fb4f4b))

- Show only the generic detail page for disabled devices
  ([#991](https://github.com/fhempy/fhempy/pull/991),
  [`48594de`](https://github.com/fhempy/fhempy/commit/48594de5b4f37e854407d092ef6e7999ffd0a627))

- **ble_monitor**: Explain missing CAP_NET_RAW when hci is not ready
  ([#988](https://github.com/fhempy/fhempy/pull/988),
  [`3f9e73f`](https://github.com/fhempy/fhempy/commit/3f9e73f5dd6038508bc01d210232e0eda94a7492))

- **ble_monitor**: Keep scanning when another program changes the adapter
  ([#989](https://github.com/fhempy/fhempy/pull/989),
  [`9ad3aea`](https://github.com/fhempy/fhempy/commit/9ad3aea83e6ebf1eee612eadd38a4636319257c0))

- **ring**: Port to ring_doorbell 0.9 with push events, stop re-login loop
  ([#990](https://github.com/fhempy/fhempy/pull/990),
  [`a3567da`](https://github.com/fhempy/fhempy/commit/a3567dacebc9931385934b1428721ce5785b0ce8))


## v2.20.0 (2026-11-17)

### Bug Fixes

- **googlecast**: Alarm sounds like an alarm system siren
  ([#986](https://github.com/fhempy/fhempy/pull/986),
  [`bd0cdd3`](https://github.com/fhempy/fhempy/commit/bd0cdd3320ab95c2a023627cadea4a9b0f104868))

- **smlight_ble_proxy**: Import pysmlight in a thread before reading the device info
  ([#985](https://github.com/fhempy/fhempy/pull/985),
  [`22c0b38`](https://github.com/fhempy/fhempy/commit/22c0b38e18ffa6797fce9695b624d80ce57f2c39))

- **tuya_smartlife**: Set colour_data on v1 devices
  ([#945](https://github.com/fhempy/fhempy/pull/945),
  [`8eb38aa`](https://github.com/fhempy/fhempy/commit/8eb38aa8ca547d4f997c700b459b599dd7be5030))

### Features

- Dashboard energy card shows the solar and usage curve of today
  ([#979](https://github.com/fhempy/fhempy/pull/979),
  [`afb1236`](https://github.com/fhempy/fhempy/commit/afb1236a8eef0de97c75008af98ca683f826d081))

- Dashboard energy page with day/week/month, cost and biggest consumers
  ([#977](https://github.com/fhempy/fhempy/pull/977),
  [`2db5cc7`](https://github.com/fhempy/fhempy/commit/2db5cc7850c36bff74e777ceaa362adf04b8c42c))

- Dashboard in French, Italian and Dutch, language chosen per tablet
  ([#980](https://github.com/fhempy/fhempy/pull/980),
  [`acf8c0b`](https://github.com/fhempy/fhempy/commit/acf8c0b2a87b6053c25d59938394440148d1bc1d))

- Dashboard texts of the new pages in French, Italian and Dutch
  ([#981](https://github.com/fhempy/fhempy/pull/981),
  [`679f59d`](https://github.com/fhempy/fhempy/commit/679f59d0c280e1b0a0805ac10486f4f3e6ba07ed))

- Dashboard views for robot vacuum, car, wallbox, heat pump and irrigation
  ([#978](https://github.com/fhempy/fhempy/pull/978),
  [`acf2585`](https://github.com/fhempy/fhempy/commit/acf2585ef9d1a78821ffcd59fae789afcd89d96b))

- **dashboard**: Accent colour per tablet, background like the lamps
  ([#971](https://github.com/fhempy/fhempy/pull/971),
  [`6d2055c`](https://github.com/fhempy/fhempy/commit/6d2055c384393bd11e5cde7b007322226eaec833))

- **dashboard**: All off in small groups, then name what stayed on
  ([#956](https://github.com/fhempy/fhempy/pull/956),
  [`b551ff2`](https://github.com/fhempy/fhempy/commit/b551ff2925c04c11f7ec67623bc2610dcfbef665))

- **dashboard**: Baby monitor in the camera live view
  ([#975](https://github.com/fhempy/fhempy/pull/975),
  [`c5592f8`](https://github.com/fhempy/fhempy/commit/c5592f802f79f32ef146eba48f67f439487d59f5))

- **dashboard**: Blinds as a window that moves with the real position
  ([#962](https://github.com/fhempy/fhempy/pull/962),
  [`3584bd7`](https://github.com/fhempy/fhempy/commit/3584bd7c03ec55978da1a714a0aa2df0247d98f4))

- **dashboard**: Calendar entries and waste collection
  ([#954](https://github.com/fhempy/fhempy/pull/954),
  [`d28e5a0`](https://github.com/fhempy/fhempy/commit/d28e5a07f8184e71ceaaea006da819b4086d9f38))

- **dashboard**: Camera page with live view and swiping
  ([#974](https://github.com/fhempy/fhempy/pull/974),
  [`8f89c4c`](https://github.com/fhempy/fhempy/commit/8f89c4c943e912e58b2f913adaa61a11385938a4))

- **dashboard**: Colour and white temperature of lights
  ([#950](https://github.com/fhempy/fhempy/pull/950),
  [`b8fe205`](https://github.com/fhempy/fhempy/commit/b8fe2050d881bc2e0e7eab33010b6460c045714c))

- **dashboard**: Doors and gates which may be open at some times
  ([#964](https://github.com/fhempy/fhempy/pull/964),
  [`fb3c22c`](https://github.com/fhempy/fhempy/commit/fb3c22c7ee3e67ca17a52a6a642d588a06a46930))

- **dashboard**: Floors with lights off and blinds down per floor
  ([#973](https://github.com/fhempy/fhempy/pull/973),
  [`a452a3c`](https://github.com/fhempy/fhempy/commit/a452a3c121d4ff1cfba7942314aadb40f90b56c8))

- **dashboard**: Good night and leave home with undo and weather warning
  ([#952](https://github.com/fhempy/fhempy/pull/952),
  [`726d250`](https://github.com/fhempy/fhempy/commit/726d250c703643dee514559181552b2f312995fe))

- **dashboard**: Grey out old values offline, tell tablets about a new version
  ([#957](https://github.com/fhempy/fhempy/pull/957),
  [`c4b9301`](https://github.com/fhempy/fhempy/commit/c4b9301bd5cdf1e1ee56219fcf0ad1d07dd4452e))

- **dashboard**: Icon switches, tile opens details, confirm scenes and unlock, tell when a command
  fails ([#946](https://github.com/fhempy/fhempy/pull/946),
  [`66046bd`](https://github.com/fhempy/fhempy/commit/66046bd7fbf6e5e339b57175439187ebb81468ee))

- **dashboard**: Info for a bug report in the settings
  ([#968](https://github.com/fhempy/fhempy/pull/968),
  [`6472e27`](https://github.com/fhempy/fhempy/commit/6472e27d605b2100b9bc3c958ca25b8975ab1ae0))

- **dashboard**: Maintenance chip and air out on high CO2
  ([#958](https://github.com/fhempy/fhempy/pull/958),
  [`a4a4023`](https://github.com/fhempy/fhempy/commit/a4a402381fc4e2a2ccbf5a3391e131a047e0dccd))

- **dashboard**: Own notices on Home, e.g. mail is here
  ([#963](https://github.com/fhempy/fhempy/pull/963),
  [`fd819aa`](https://github.com/fhempy/fhempy/commit/fd819aa94fcd951dc689812f16750b739fa48b69))

- **dashboard**: PIN for the settings ([#955](https://github.com/fhempy/fhempy/pull/955),
  [`9931feb`](https://github.com/fhempy/fhempy/commit/9931feb26974cace510cfe400fd70e53ef49f1ee))

- **dashboard**: Plugs which only measure ([#976](https://github.com/fhempy/fhempy/pull/976),
  [`128d0b0`](https://github.com/fhempy/fhempy/commit/128d0b0113f2ffe0145360a49f3b9cf8c753d145))

- **dashboard**: Presence in the room cards ([#965](https://github.com/fhempy/fhempy/pull/965),
  [`ae6473b`](https://github.com/fhempy/fhempy/commit/ae6473b7ed8eeb55f8bfbdefd2cafba63b95cdee))

- **dashboard**: Room popup with temperature ring and group sliders
  ([#949](https://github.com/fhempy/fhempy/pull/949),
  [`ec48c4f`](https://github.com/fhempy/fhempy/commit/ec48c4fa8ec36f0de7210982b9c40a556d991b77))

- **dashboard**: Screensaver time per tablet, what is still coming today
  ([#966](https://github.com/fhempy/fhempy/pull/966),
  [`719881d`](https://github.com/fhempy/fhempy/commit/719881d657dce9325444680c0bac5a3e7b398046))

- **dashboard**: Settings explain themselves and show what is worth a look
  ([#969](https://github.com/fhempy/fhempy/pull/969),
  [`b9a645a`](https://github.com/fhempy/fhempy/commit/b9a645a279415291f19e494d22067ab5bd9fcba7))

- **dashboard**: Simple display for slow tablets ([#967](https://github.com/fhempy/fhempy/pull/967),
  [`c707695`](https://github.com/fhempy/fhempy/commit/c70769550ef13127df5f7fc065d508911308371a))

- **dashboard**: Smoke, water and alarm system with full screen alarm
  ([#959](https://github.com/fhempy/fhempy/pull/959),
  [`df7a7b4`](https://github.com/fhempy/fhempy/commit/df7a7b4bed88d7c152244d763c103d8d6e69fb82))

- **dashboard**: Status chips on Home with overviews
  ([#948](https://github.com/fhempy/fhempy/pull/948),
  [`611bd00`](https://github.com/fhempy/fhempy/commit/611bd0039699d064b4138f404e2a4f8ca8bb8f54))

- **dashboard**: Switch off timers for lights, switches and fans
  ([#947](https://github.com/fhempy/fhempy/pull/947),
  [`0cb7fc0`](https://github.com/fhempy/fhempy/commit/0cb7fc094a76f4468795069121d294e32e8131cd))

- **dashboard**: Thermostat ring to drag, flame only when the valve is open
  ([#961](https://github.com/fhempy/fhempy/pull/961),
  [`83bd419`](https://github.com/fhempy/fhempy/commit/83bd419e216d960814c9d953bd909731ab1233a1))

- **dashboard**: Tile sizes and headings in the edit mode
  ([#972](https://github.com/fhempy/fhempy/pull/972),
  [`c8eb5a4`](https://github.com/fhempy/fhempy/commit/c8eb5a4be05af8ff299d0a8496af2e1976409f34))

- **dashboard**: Washing machine, dryer and dishwasher done from the power
  ([#960](https://github.com/fhempy/fhempy/pull/960),
  [`50b1b90`](https://github.com/fhempy/fhempy/commit/50b1b9093d80c53bcdffc2cecb22f208d0524941))

- **dashboard**: Weather details with hours, days, sunrise and sunset
  ([#953](https://github.com/fhempy/fhempy/pull/953),
  [`741b2b0`](https://github.com/fhempy/fhempy/commit/741b2b01085374b8ed70b9a84ec8d7dab5c7d83c))

- **dashboard**: Welcome tour as the last step of the setup
  ([#970](https://github.com/fhempy/fhempy/pull/970),
  [`9f63d9b`](https://github.com/fhempy/fhempy/commit/9f63d9be96b71a8638580284a8f83963d555bc7d))

- **googlecast**: Add alarm command with sound and display message
  ([#984](https://github.com/fhempy/fhempy/pull/984),
  [`55835ab`](https://github.com/fhempy/fhempy/commit/55835abdc3ceb2ac1e960d64e973ddfb1c7d1808))


## v2.19.0 (2026-11-15)

### Bug Fixes

- **ble_monitor**: No KeyError for sensor types missing in MEASUREMENT_DICT (TP357/TP359)
  ([#937](https://github.com/fhempy/fhempy/pull/937),
  [`26b58f9`](https://github.com/fhempy/fhempy/commit/26b58f9f528bf4fb8ef0c219dc11f611ec70904b))

- **ble_monitor**: Support ThermoPro TP357S with battery level
  ([#941](https://github.com/fhempy/fhempy/pull/941),
  [`805e5fc`](https://github.com/fhempy/fhempy/commit/805e5fc34c60ee8283342b032a5a3f9b5020ea85))

- **matter**: Keep README command table intact ([#934](https://github.com/fhempy/fhempy/pull/934),
  [`034eb6c`](https://github.com/fhempy/fhempy/commit/034eb6cf019d3aaa56abf193d2d86ce3a9f1ffce))

- **tests**: Timeline curve test failed in the first minute of an hour
  ([#935](https://github.com/fhempy/fhempy/pull/935),
  [`beaa3d5`](https://github.com/fhempy/fhempy/commit/beaa3d50b2a71dd4e50f59140570681045763850))

### Documentation

- **readme**: Recommend separate fhempy-docker containers, document Bluetooth/Matter in Docker
  ([#939](https://github.com/fhempy/fhempy/pull/939),
  [`ea4c2a4`](https://github.com/fhempy/fhempy/commit/ea4c2a489ac05703abe2305ca05d607aa2b41487))

### Features

- **ble_monitor**: Sync the BLE parser with ble_monitor monthly
  ([#943](https://github.com/fhempy/fhempy/pull/943),
  [`241f6e9`](https://github.com/fhempy/fhempy/commit/241f6e94011c58ae5fe855013c5886162f07f7d0))

- **ble_monitor**: Use the BLE parser of ble_monitor instead of bleparser
  ([#942](https://github.com/fhempy/fhempy/pull/942),
  [`543d925`](https://github.com/fhempy/fhempy/commit/543d925b67ea2ce2947d170a2dc8929e07234fd8))

- **matter**: Continuous dimming with dim_up/dim_down/dim_stop
  ([#933](https://github.com/fhempy/fhempy/pull/933),
  [`0423bc0`](https://github.com/fhempy/fhempy/commit/0423bc09b7c5f16a4dbdd9ad37ebcedc50c5a6c4))


## v2.18.0 (2026-11-13)

### Bug Fixes

- Find sleeping iPhones in resident search and arp_presence
  ([#922](https://github.com/fhempy/fhempy/pull/922),
  [`1c7f1f4`](https://github.com/fhempy/fhempy/commit/1c7f1f40236b550a4504040d7d1e8d3f8b75856e))

### Features

- Smlight_ble_proxy, SMLIGHT SLZB gateways as Bluetooth receivers
  ([#931](https://github.com/fhempy/fhempy/pull/931),
  [`4c0e3bc`](https://github.com/fhempy/fhempy/commit/4c0e3bc98ccc5c4d4625cf5ac6c1601ae7e129a4))

- **matter**: Reading thread_neighbor_list with the names of the Thread neighbors
  ([#929](https://github.com/fhempy/fhempy/pull/929),
  [`339bba7`](https://github.com/fhempy/fhempy/commit/339bba7ad95d019c9e9e8ddc867b8403a0f8de90))


## v2.17.3 (2026-11-07)

### Bug Fixes

- **esphome**: Device Builder in worker imported fhempy esphome.py instead of esphome package
  ([#921](https://github.com/fhempy/fhempy/pull/921),
  [`2524d6c`](https://github.com/fhempy/fhempy/commit/2524d6cfa4bc5e2b32e4b3e74ff6fe13dceead06))


## v2.17.2 (2026-11-07)

### Bug Fixes

- **ring**: Send Accept: application/json and hardware_id on all Ring API requests
  ([#919](https://github.com/fhempy/fhempy/pull/919),
  [`b994fc6`](https://github.com/fhempy/fhempy/commit/b994fc6f5766c53513e863aed74d85259a783042))


## v2.17.1 (2026-11-07)

### Bug Fixes

- **ble_monitor**: Skip malformed advertisements instead of logging errors
  ([#915](https://github.com/fhempy/fhempy/pull/915),
  [`aa8ae2e`](https://github.com/fhempy/fhempy/commit/aa8ae2e5a160ec2d6c385075975489b7d22c152f))

- **esphome_ble_proxy**: Accept Base64 encryption keys ending with '='
  ([#918](https://github.com/fhempy/fhempy/pull/918),
  [`55d5094`](https://github.com/fhempy/fhempy/commit/55d509414f02e1201b972408018b87c36c695d61))


## v2.17.0 (2026-11-06)

### Bug Fixes

- **bluetoothle**: Pair PIN devices via ESPHome proxy, fall back to local adapter
  ([#914](https://github.com/fhempy/fhempy/pull/914),
  [`977a16f`](https://github.com/fhempy/fhempy/commit/977a16ffbbf64b12ff6e1e2fa8ab6aeb090d08fd))

### Features

- Use ESPHome Bluetooth proxies for all Bluetooth LE modules
  ([#913](https://github.com/fhempy/fhempy/pull/913),
  [`d73bc6f`](https://github.com/fhempy/fhempy/commit/d73bc6f0d95158135d7211a91cf8e56acabc84c4))


## v2.16.2 (2026-11-06)

### Bug Fixes

- **ring**: Sign in via Ring OAuth v2 (PKCE) to avoid HTTP 406
  ([#912](https://github.com/fhempy/fhempy/pull/912),
  [`7a0f0b4`](https://github.com/fhempy/fhempy/commit/7a0f0b4ac40b54fd51017335ec506048f741d14c))


## v2.16.1 (2026-11-06)

### Bug Fixes

- **workers**: Move modules out of the core if an installed dependency conflicts
  ([#911](https://github.com/fhempy/fhempy/pull/911),
  [`a2f54a9`](https://github.com/fhempy/fhempy/commit/a2f54a9976291f9c6c45d0d046968362e3f20f7c))


## v2.16.0 (2026-11-06)

### Bug Fixes

- **matter_bridge**: One device with a value out of range no longer hides all devices
  ([#907](https://github.com/fhempy/fhempy/pull/907),
  [`3bdd022`](https://github.com/fhempy/fhempy/commit/3bdd0221e67f3fa627ea54d58e25e156f12af1e1))

### Features

- Quiet logging for devices which keep retrying ([#904](https://github.com/fhempy/fhempy/pull/904),
  [`d4c2067`](https://github.com/fhempy/fhempy/commit/d4c2067ec2e7613e939c1d3ffc876440e85a5606))

- Run conflicting or blocking modules in worker processes automatically
  ([#905](https://github.com/fhempy/fhempy/pull/905),
  [`c19b35a`](https://github.com/fhempy/fhempy/commit/c19b35afbdebf439f1d15cd3bd8ad6cc1b5331b4))

- Typed BindingsIo operations instead of Perl code (protocol 2)
  ([#908](https://github.com/fhempy/fhempy/pull/908),
  [`b6f18ad`](https://github.com/fhempy/fhempy/commit/b6f18ad9c7a4d6b2c12e604b9e19921497de5cba))

- Update dependencies, aiomqtt 2 and meross-iot 0.4.10 via worker processes
  ([#906](https://github.com/fhempy/fhempy/pull/906),
  [`bdfbf28`](https://github.com/fhempy/fhempy/commit/bdfbf28d7189e2b11e64f390b51435681c35308b))


## v2.15.0 (2026-11-06)

### Features

- **skoda_api**: New module for the official MyŠkoda Public API
  ([#902](https://github.com/fhempy/fhempy/pull/902),
  [`00a4a61`](https://github.com/fhempy/fhempy/commit/00a4a6178f93c047f1e3309ef20711a344bf5a7e))


## v2.14.6 (2026-11-05)

### Bug Fixes

- First encryption or decryption doesn't block fhempy for up to 2 seconds anymore
  ([#882](https://github.com/fhempy/fhempy/pull/882),
  [`dc76f1f`](https://github.com/fhempy/fhempy/commit/dc76f1f7aad5866b5a23ea92d1fac97b5150ffb3))

- Idle fhempy uses ~80% less CPU, loop watchdog doesn't wake the loop anymore
  ([#879](https://github.com/fhempy/fhempy/pull/879),
  [`362adbd`](https://github.com/fhempy/fhempy/commit/362adbd2662ae74d395e14f116b99f8efa7f59d0))

- Less CPU per FHEM message, replies are handled without a task
  ([#880](https://github.com/fhempy/fhempy/pull/880),
  [`b1f9907`](https://github.com/fhempy/fhempy/commit/b1f990791597b1e6e34e1a408a8bf101aec9dde4))

- ~26% less RAM, no aiohttp for fhempy's own requests, freed memory is given back
  ([#878](https://github.com/fhempy/fhempy/pull/878),
  [`049c20a`](https://github.com/fhempy/fhempy/commit/049c20a33e498d95c2abb07fc5e47563dfd3cc9d))

- **autodiscovery**: Busy Bluetooth adapter is one error line without traceback
  ([#890](https://github.com/fhempy/fhempy/pull/890),
  [`42b774c`](https://github.com/fhempy/fhempy/commit/42b774c4def09d33a675be41babe2bf2ea40622c))

- **ble_monitor**: Scan restarts only once at startup, no 'Event loop stopped' error
  ([#883](https://github.com/fhempy/fhempy/pull/883),
  [`9726c2b`](https://github.com/fhempy/fhempy/commit/9726c2b79f5d01ef0e2fdc4ea49efd2e9995529f))

- **dashboard**: Load music covers and station logos completely
  ([#895](https://github.com/fhempy/fhempy/pull/895),
  [`efed18b`](https://github.com/fhempy/fhempy/commit/efed18b36f0a88aae708b60cfc78aa40b71ad1cf))

- **dashboard**: Reload covers the browser cached cut off
  ([#898](https://github.com/fhempy/fhempy/pull/898),
  [`d81903c`](https://github.com/fhempy/fhempy/commit/d81903c9fca5da4518c7246de5dd185e44f10267))

- **dashboard**: Zigbee2mqtt dimmer shown on while off
  ([#896](https://github.com/fhempy/fhempy/pull/896),
  [`05c486c`](https://github.com/fhempy/fhempy/commit/05c486c8075f3cb20a9a98726ac62f849e32a895))

- **dlna_dmr**: Port in use and closed session are one error line
  ([#900](https://github.com/fhempy/fhempy/pull/900),
  [`df4f2f4`](https://github.com/fhempy/fhempy/commit/df4f2f41f52628ce002d59b04a816a55b7e12f6d))

- **eq3bt**: Import the BlueZ backend of bleak in a thread
  ([#894](https://github.com/fhempy/fhempy/pull/894),
  [`0a4877b`](https://github.com/fhempy/fhempy/commit/0a4877bcbce34036e1182fa0ac1d955f83bce6b9))

- **googlecast**: Set no longer crashes while Define is still running
  ([#897](https://github.com/fhempy/fhempy/pull/897),
  [`3c86333`](https://github.com/fhempy/fhempy/commit/3c86333ec09982cf13fb19582abefedca99a4520))

- **mantra_ble**: More reliable commands for lamps further away, longer BLE beacon durations
  ([#875](https://github.com/fhempy/fhempy/pull/875),
  [`2814bb5`](https://github.com/fhempy/fhempy/commit/2814bb5451425d1c89d08da606e9e02dde207f6b))

- **prusalink**: Creating the HTTP client doesn't block fhempy anymore
  ([#887](https://github.com/fhempy/fhempy/pull/887),
  [`cd6ae5b`](https://github.com/fhempy/fhempy/commit/cd6ae5bb2fc34283346d7eb933dc207817e9e3b4))

- **push**: Also load the OpenSSL backend of cryptography in the thread
  ([#891](https://github.com/fhempy/fhempy/pull/891),
  [`28a5643`](https://github.com/fhempy/fhempy/commit/28a56433c850deec2d0b3b9734b907eef6253387))

- **push**: First start doesn't block fhempy while cryptography is imported
  ([#886](https://github.com/fhempy/fhempy/pull/886),
  [`691a1a7`](https://github.com/fhempy/fhempy/commit/691a1a7997c75f24605988792442d3283ec45abc))

- **remote_access**: Import aiohttp in a thread ([#892](https://github.com/fhempy/fhempy/pull/892),
  [`2620653`](https://github.com/fhempy/fhempy/commit/2620653d932e38e26b396fd6545628a07a891f21))

- **remote_access**: Logout during a running check doesn't leave Funnel enabled
  ([#889](https://github.com/fhempy/fhempy/pull/889),
  [`257e34a`](https://github.com/fhempy/fhempy/commit/257e34a4c626a50c3dd68bb41f41b48a5394f62b))

- **scooter**: Import the BlueZ backend of bleak in a thread
  ([#893](https://github.com/fhempy/fhempy/pull/893),
  [`c3f8fc5`](https://github.com/fhempy/fhempy/commit/c3f8fc521844e82f514607e0f2f2cb6e1f4ef170))

- **scooter**: Miauth/cryptography is imported in a thread, no block at startup
  ([#888](https://github.com/fhempy/fhempy/pull/888),
  [`7be2afe`](https://github.com/fhempy/fhempy/commit/7be2afea626d4146da1937a6b0ac698f222e604d))

- **scooter**: No BleakDBusError InProgress next to the shared Bluetooth scan
  ([#884](https://github.com/fhempy/fhempy/pull/884),
  [`704489f`](https://github.com/fhempy/fhempy/commit/704489f45fa4c38f630960da51bfcbea4ab7ab18))

- **timeline**: FHEM sends many events in parts of 500, no long block after MQTT bursts
  ([#885](https://github.com/fhempy/fhempy/pull/885),
  [`1f204ce`](https://github.com/fhempy/fhempy/commit/1f204cec53810832c14c9b6ec47e1ba5c3009800))

### Features

- FHEM needs up to 64% less CPU for readings updates of fhempy devices
  ([#881](https://github.com/fhempy/fhempy/pull/881),
  [`1e700d3`](https://github.com/fhempy/fhempy/commit/1e700d37c30a007cb7e9149753fd45187d70769d))

- **dashboard**: Station logo next to the song cover, correct preset logos
  ([#899](https://github.com/fhempy/fhempy/pull/899),
  [`f101b35`](https://github.com/fhempy/fhempy/commit/f101b35b6ebe853834368d6fc1b7c75ff35e8e8d))

- **matter**: Readings for Thread role, device type and RSSI
  ([#877](https://github.com/fhempy/fhempy/pull/877),
  [`8d1762a`](https://github.com/fhempy/fhempy/commit/8d1762a7ed16c5b187eeb7c1dbd289a125c27e9e))

- **pr-tester**: --yes flag and self update from newest master commit
  ([#901](https://github.com/fhempy/fhempy/pull/901),
  [`f76aecd`](https://github.com/fhempy/fhempy/commit/f76aecd3fc62cec826334945359782e2e10e7034))


## v2.14.5 (2026-11-05)

### Bug Fixes

- No 'partially initialized module aiohttp' warning when two tasks import it at once
  ([#873](https://github.com/fhempy/fhempy/pull/873),
  [`cfe8f2e`](https://github.com/fhempy/fhempy/commit/cfe8f2e196faaa84c3d3a2b8f88c04f2fca53ee6))


## v2.14.4 (2026-11-04)

### Bug Fixes

- No Perl warning when BindingsIo messages are processed recursively
  ([#871](https://github.com/fhempy/fhempy/pull/871),
  [`ffa2f64`](https://github.com/fhempy/fhempy/commit/ffa2f649ea444228d2e53c5a10ecdf826627581f))

- **autodiscovery**: Paired Matter devices not offered again after a restart
  ([#869](https://github.com/fhempy/fhempy/pull/869),
  [`c0dab8f`](https://github.com/fhempy/fhempy/commit/c0dab8f271e1edc600a31e957a1e4552be51c60b))


## v2.14.3 (2026-11-04)

### Bug Fixes

- Dashboard CPU load from events (header rebuilt for every event)
  ([#864](https://github.com/fhempy/fhempy/pull/864),
  [`7072018`](https://github.com/fhempy/fhempy/commit/7072018e29e96e0451c448da5577e6559d8e468a))

- Eq3bt sends far fewer commands to FHEM (CPU load)
  ([#867](https://github.com/fhempy/fhempy/pull/867),
  [`1db16db`](https://github.com/fhempy/fhempy/commit/1db16dbe5367b9c58714274de275d64a5309dc87))

- Import aiohttp in a thread at startup ([#866](https://github.com/fhempy/fhempy/pull/866),
  [`80e7d0a`](https://github.com/fhempy/fhempy/commit/80e7d0a291685040c7c4c6d9a46f0383068ba850))

- Single semicolons in default devStateIcon ([#865](https://github.com/fhempy/fhempy/pull/865),
  [`c47a021`](https://github.com/fhempy/fhempy/commit/c47a02112e30f482ceea823334a092a4b550daed))


## v2.14.2 (2026-11-03)

### Features

- **dashboard**: DOIF inputs (readingList/setList) on the tablets
  ([#861](https://github.com/fhempy/fhempy/pull/861),
  [`483688f`](https://github.com/fhempy/fhempy/commit/483688fd4c0e3f598b87cf20c95f8675c3afc3ce))

- **dashboard**: Fan tile and fan control of ceiling fans with light
  ([#860](https://github.com/fhempy/fhempy/pull/860),
  [`dbd6a81`](https://github.com/fhempy/fhempy/commit/dbd6a8193c89a7f742eb3e4f334488c3631de7e7))


## v2.14.1 (2026-11-03)

### Bug Fixes

- Dashboard no longer keeps FHEM busy ([#855](https://github.com/fhempy/fhempy/pull/855),
  [`f16a12c`](https://github.com/fhempy/fhempy/commit/f16a12c40951d81246e935dba0269b90b70a135b))

- Dashboard shows open and running devices only of the rooms the tablet shows
  ([#857](https://github.com/fhempy/fhempy/pull/857),
  [`844bd53`](https://github.com/fhempy/fhempy/commit/844bd53b425f670ac98f51851451eb70f993327e))

### Features

- Ceiling fans with light in Matter apps, mantra_ble fan_pct/fan_mode
  ([#858](https://github.com/fhempy/fhempy/pull/858),
  [`442ed44`](https://github.com/fhempy/fhempy/commit/442ed443ba0f0a826e828345334a7c814df66da5))

- **dashboard**: Music players with cover, play/pause, next/previous, volume and presets
  ([#859](https://github.com/fhempy/fhempy/pull/859),
  [`ae4f82f`](https://github.com/fhempy/fhempy/commit/ae4f82fb5504cf0003cfdb010e96a67776f71764))


## v2.14.0 (2026-11-03)

### Bug Fixes

- **fhempyServer**: Logfile attribute is used after FHEM restarts
  ([#852](https://github.com/fhempy/fhempy/pull/852),
  [`d895d5c`](https://github.com/fhempy/fhempy/commit/d895d5c590c80c1755ad959f51053e137987d06c))

- **matter**: Set the time of devices with a clock
  ([#853](https://github.com/fhempy/fhempy/pull/853),
  [`dea749b`](https://github.com/fhempy/fhempy/commit/dea749b3818e78614ebea4309e92233e7338d3bb))

### Features

- Tablet dashboard for wall, couch and door tablets
  ([#846](https://github.com/fhempy/fhempy/pull/846),
  [`fb81740`](https://github.com/fhempy/fhempy/commit/fb81740e6187105dee3e9e724678e97126d0fcb6))

- **matter**: Explain Bluetooth and Thread route pitfalls when pairing
  ([#847](https://github.com/fhempy/fhempy/pull/847),
  [`4df14ee`](https://github.com/fhempy/fhempy/commit/4df14ee675b16db4c777193970c19a18fef420ee))

- **matter**: Firmware updates for Matter devices
  ([#854](https://github.com/fhempy/fhempy/pull/854),
  [`966d2a1`](https://github.com/fhempy/fhempy/commit/966d2a1a6df983de0b0c70ad6b38e0db02bcb631))


## v2.13.8 (2026-10-31)

### Bug Fixes

- **timeline**: Off again is no new entry ([#845](https://github.com/fhempy/fhempy/pull/845),
  [`706bdb4`](https://github.com/fhempy/fhempy/commit/706bdb4aec21a16d365830ca63b4e2ba6e5393bb))


## v2.13.7 (2026-10-31)

### Bug Fixes

- **matter_bridge**: Devices with extra sensors no longer offline in Google Home
  ([#841](https://github.com/fhempy/fhempy/pull/841),
  [`1fa1ff6`](https://github.com/fhempy/fhempy/commit/1fa1ff6a1d2d6a7c8ea0e67f327af9a214fceb18))

### Features

- **autodiscovery**: Show what found MQTT devices can do
  ([#844](https://github.com/fhempy/fhempy/pull/844),
  [`80bccd0`](https://github.com/fhempy/fhempy/commit/80bccd0be01bb2758f0c991e5ac36189e0026215))


## v2.13.6 (2026-10-30)


## v2.13.5 (2026-10-30)

### Bug Fixes

- Default icons and attributes are set only once per device
  ([#836](https://github.com/fhempy/fhempy/pull/836),
  [`6f02a4b`](https://github.com/fhempy/fhempy/commit/6f02a4b9d673efe8cf183a13d1910c0b20324b26))

- **matter_bridge**: Show extra sensors of a FHEM device in one Matter device
  ([#837](https://github.com/fhempy/fhempy/pull/837),
  [`ce93347`](https://github.com/fhempy/fhempy/commit/ce93347fe319dd78ffe9fe56c022ce53549d466e))

- **timeline**: Device history shows how often and how long a door was open
  ([#840](https://github.com/fhempy/fhempy/pull/840),
  [`b894e28`](https://github.com/fhempy/fhempy/commit/b894e28bd12e9bdf92b1a03226f7c2f6b14ae4de))

- **timeline**: Tiny changes like GPS jitter no longer look like jumps in curves
  ([#838](https://github.com/fhempy/fhempy/pull/838),
  [`e45a12c`](https://github.com/fhempy/fhempy/commit/e45a12c4d1a87e79175ec8c2c55c5c6987a55a26))

- **timeline**: Write events to the database only every 60 seconds
  ([#832](https://github.com/fhempy/fhempy/pull/832),
  [`5826a8c`](https://github.com/fhempy/fhempy/commit/5826a8c194b851d21df29d068acf8ab61e10e147))

### Performance Improvements

- **timeline**: Load curves per day when shown, start with two days
  ([#839](https://github.com/fhempy/fhempy/pull/839),
  [`ce0abb3`](https://github.com/fhempy/fhempy/commit/ce0abb3742b2946e6444f16e4d55fdaf412bcb86))


## v2.13.4 (2026-10-30)

### Features

- **matter_bridge**: Choose many devices at once ([#834](https://github.com/fhempy/fhempy/pull/834),
  [`a911f75`](https://github.com/fhempy/fhempy/commit/a911f756b9e6ec5167adb4b40d426ed86b94981e))


## v2.13.3 (2026-10-30)

### Bug Fixes

- **timeline**: Charts fill the width on phones ([#830](https://github.com/fhempy/fhempy/pull/830),
  [`f68957d`](https://github.com/fhempy/fhempy/commit/f68957d1dd169b8b0794023092ca09be2d48b35f))

### Performance Improvements

- **timeline**: Draw days and curves only when they come into view
  ([#831](https://github.com/fhempy/fhempy/pull/831),
  [`a8d9456`](https://github.com/fhempy/fhempy/commit/a8d945670473fbe1a930fe7bdb85bb72523b99ab))


## v2.13.2 (2026-10-29)

### Bug Fixes

- **timeline**: Build the story outside the event loop
  ([#827](https://github.com/fhempy/fhempy/pull/827),
  [`e973d01`](https://github.com/fhempy/fhempy/commit/e973d01e764221e24ce19836ac28344b8673b96f))


## v2.13.1 (2026-10-29)

### Features

- **timeline**: Device history for doors, lights, motion and buttons
  ([#826](https://github.com/fhempy/fhempy/pull/826),
  [`a74399d`](https://github.com/fhempy/fhempy/commit/a74399d82a2bc20000dd1d84e1fced9ab054a208))

- **timeline**: Device history for doors, lights, motion and buttons
  ([#825](https://github.com/fhempy/fhempy/pull/825),
  [`8152673`](https://github.com/fhempy/fhempy/commit/815267337538b0684d23ff5a294a8f7ecfc1e71e))

- **timeline**: Hide or stop recording single values, prune recorded events
  ([#826](https://github.com/fhempy/fhempy/pull/826),
  [`a74399d`](https://github.com/fhempy/fhempy/commit/a74399d82a2bc20000dd1d84e1fced9ab054a208))

- **timeline**: Readable device history (thermostat target curve, doors, lights, buttons)
  ([#825](https://github.com/fhempy/fhempy/pull/825),
  [`8152673`](https://github.com/fhempy/fhempy/commit/815267337538b0684d23ff5a294a8f7ecfc1e71e))

- **timeline**: Thermostats with target temperature curve, readable device history
  ([#826](https://github.com/fhempy/fhempy/pull/826),
  [`a74399d`](https://github.com/fhempy/fhempy/commit/a74399d82a2bc20000dd1d84e1fced9ab054a208))

- **timeline**: Thermostats with target temperature curve, readable device history
  ([#825](https://github.com/fhempy/fhempy/pull/825),
  [`8152673`](https://github.com/fhempy/fhempy/commit/815267337538b0684d23ff5a294a8f7ecfc1e71e))

### Refactoring

- **timeline**: Smaller functions for SonarCloud (complexity, parameter count)
  ([#826](https://github.com/fhempy/fhempy/pull/826),
  [`a74399d`](https://github.com/fhempy/fhempy/commit/a74399d82a2bc20000dd1d84e1fced9ab054a208))

- **timeline**: Smaller functions for SonarCloud (complexity, parameter count)
  ([#825](https://github.com/fhempy/fhempy/pull/825),
  [`8152673`](https://github.com/fhempy/fhempy/commit/815267337538b0684d23ff5a294a8f7ecfc1e71e))


## v2.13.0 (2026-10-29)

### Bug Fixes

- SonarCloud reliability findings ([#821](https://github.com/fhempy/fhempy/pull/821),
  [`4c97c27`](https://github.com/fhempy/fhempy/commit/4c97c275508c0f4191bc654466fd8304521fb4d7))

- **timeline**: Full page only in a room of its own, link to device settings
  ([#820](https://github.com/fhempy/fhempy/pull/820),
  [`a316bef`](https://github.com/fhempy/fhempy/commit/a316befdce71d659714a048c43e5e09152e9b7d6))

### Chores

- Remove accidentally added uv.lock ([#821](https://github.com/fhempy/fhempy/pull/821),
  [`4c97c27`](https://github.com/fhempy/fhempy/commit/4c97c275508c0f4191bc654466fd8304521fb4d7))

### Features

- **autodiscovery**: Set up MQTT/Zigbee2MQTT devices in FHEM again like new ones, the name stays
  ([#816](https://github.com/fhempy/fhempy/pull/816),
  [`cbdaa41`](https://github.com/fhempy/fhempy/commit/cbdaa41b75b4efc0a26531bedd4cb88d19ee3692))

- **homekit**: HomeKit devices via Bluetooth LE ([#817](https://github.com/fhempy/fhempy/pull/817),
  [`38dbc52`](https://github.com/fhempy/fhempy/commit/38dbc52ec6b87382afeb682be201fc96a98fbf46))

- **timeline**: Click a curve to open it big in a popup
  ([#818](https://github.com/fhempy/fhempy/pull/818),
  [`17421f3`](https://github.com/fhempy/fhempy/commit/17421f3bfb368c6218448c956c4ec594f967777d))

- **timeline**: Curves grouped by device with values on hover, repeated "on" continues the entry
  ([#815](https://github.com/fhempy/fhempy/pull/815),
  [`5c06fb8`](https://github.com/fhempy/fhempy/commit/5c06fb857cdf3455db9255f8fd37f58d73f13b30))


## v2.12.1 (2026-10-29)

### Bug Fixes

- Fhempy creates its own Python environment in containers like fhem-docker
  ([#814](https://github.com/fhempy/fhempy/pull/814),
  [`20d77ec`](https://github.com/fhempy/fhempy/commit/20d77ec883ca332776123a8bbcc7b5051be5ccbc))

- **deps**: Bump actions/checkout from 5 to 7 ([#770](https://github.com/fhempy/fhempy/pull/770),
  [`56e49ab`](https://github.com/fhempy/fhempy/commit/56e49abef69376f47a3de5ecb19dfaf2b18d0c25))

- **deps**: Bump brotlicffi from 1.2.0.2 to 1.2.1.0
  ([#745](https://github.com/fhempy/fhempy/pull/745),
  [`8f4991b`](https://github.com/fhempy/fhempy/commit/8f4991b98364fa78b96f80cd1c25516146ea9112))

- **deps**: Bump EndBug/add-and-commit from 9 to 11
  ([#771](https://github.com/fhempy/fhempy/pull/771),
  [`0f87ad6`](https://github.com/fhempy/fhempy/commit/0f87ad661055f64ab98f3c60e99898b6c697a86d))

- **deps**: Bump fhem/fhem-controls-actions from 2.3.0 to 4.0.2
  ([#769](https://github.com/fhempy/fhempy/pull/769),
  [`6a14620`](https://github.com/fhempy/fhempy/commit/6a146205e55234cb47e3acca0040d6aa5296e768))

- **deps**: Bump python-dateutil from 2.9.0.post0 to 3.0.0
  ([#772](https://github.com/fhempy/fhempy/pull/772),
  [`4672036`](https://github.com/fhempy/fhempy/commit/4672036a3c7b101a6573caec8e797d66cd964abe))

- **deps**: Bump shogo82148/actions-setup-perl from 1.33.0 to 1.44.3
  ([#774](https://github.com/fhempy/fhempy/pull/774),
  [`08b23e5`](https://github.com/fhempy/fhempy/commit/08b23e5426e055bf33d20a33aade227ece3c9e98))

- **deps**: Bump virtualenv to 21.15.1 ([#748](https://github.com/fhempy/fhempy/pull/748),
  [`c8cd9e0`](https://github.com/fhempy/fhempy/commit/c8cd9e0771f1a2a673905413012a1eb66e63305e))

- **deps**: Update esphome to 2026.10.1 ([#805](https://github.com/fhempy/fhempy/pull/805),
  [`dc414e0`](https://github.com/fhempy/fhempy/commit/dc414e079bc583ffa963577a6d4323757470c2b7))

- **deps**: Update pychromecast to 14.1.0 ([#806](https://github.com/fhempy/fhempy/pull/806),
  [`6ebb83a`](https://github.com/fhempy/fhempy/commit/6ebb83a4d22689e6da1e8a968145e5fde01e9fc0))

- **gree_climate**: Update greeclimate to 4.1.0 ([#813](https://github.com/fhempy/fhempy/pull/813),
  [`897b080`](https://github.com/fhempy/fhempy/commit/897b08085775aaf064cedb0502bd2968ed7b8004))

- **remote_access**: Keep Tailscale running while fhempy updates
  ([#807](https://github.com/fhempy/fhempy/pull/807),
  [`ff54db3`](https://github.com/fhempy/fhempy/commit/ff54db3d5793343d310ed8cc9d474d01c861b520))

- **tibber**: Update pyTibber to 0.39.1 ([#812](https://github.com/fhempy/fhempy/pull/812),
  [`edf4674`](https://github.com/fhempy/fhempy/commit/edf467454d6d955861e447b8491d5ba1301fad57))

### Build System

- **deps-dev**: Bump brotlicffi from 1.2.0.2 to 1.2.1.0
  ([#745](https://github.com/fhempy/fhempy/pull/745),
  [`8f4991b`](https://github.com/fhempy/fhempy/commit/8f4991b98364fa78b96f80cd1c25516146ea9112))

- **deps-dev**: Bump python-dateutil from 2.9.0.post0 to 3.0.0
  ([#772](https://github.com/fhempy/fhempy/pull/772),
  [`4672036`](https://github.com/fhempy/fhempy/commit/4672036a3c7b101a6573caec8e797d66cd964abe))

- **deps-dev**: Bump virtualenv from 21.14.11 to 21.14.13
  ([#748](https://github.com/fhempy/fhempy/pull/748),
  [`c8cd9e0`](https://github.com/fhempy/fhempy/commit/c8cd9e0771f1a2a673905413012a1eb66e63305e))

### Chores

- Relock after master update ([#745](https://github.com/fhempy/fhempy/pull/745),
  [`8f4991b`](https://github.com/fhempy/fhempy/commit/8f4991b98364fa78b96f80cd1c25516146ea9112))

- Relock after master update ([#748](https://github.com/fhempy/fhempy/pull/748),
  [`c8cd9e0`](https://github.com/fhempy/fhempy/commit/c8cd9e0771f1a2a673905413012a1eb66e63305e))

- Update manifest.json for python-dateutil 3.0.0 ([#772](https://github.com/fhempy/fhempy/pull/772),
  [`4672036`](https://github.com/fhempy/fhempy/commit/4672036a3c7b101a6573caec8e797d66cd964abe))


## v2.12.0 (2026-10-28)

### Bug Fixes

- **timeline**: Opened groups and curves stay open after Show less
  ([#802](https://github.com/fhempy/fhempy/pull/802),
  [`cd65755`](https://github.com/fhempy/fhempy/commit/cd6575559b97dc3fd0228b6db1921a70de9ab91e))

### Features

- **autodiscovery**: Offer deleted devices again, search and collapsed sections in Found devices
  ([#801](https://github.com/fhempy/fhempy/pull/801),
  [`7e5c941`](https://github.com/fhempy/fhempy/commit/7e5c94188c36e0edf603b84a8ee15a516e77243e))

- **timeline**: Newest events on top, only the timeline scrolls
  ([#802](https://github.com/fhempy/fhempy/pull/802),
  [`cd65755`](https://github.com/fhempy/fhempy/commit/cd6575559b97dc3fd0228b6db1921a70de9ab91e))

- **timeline**: Newest events on top, only the timeline scrolls, opened sections stay open
  ([#802](https://github.com/fhempy/fhempy/pull/802),
  [`cd65755`](https://github.com/fhempy/fhempy/commit/cd6575559b97dc3fd0228b6db1921a70de9ab91e))

- **timeline**: Only on change also for story entries
  ([#803](https://github.com/fhempy/fhempy/pull/803),
  [`63f63c6`](https://github.com/fhempy/fhempy/commit/63f63c681225d96212d1f0798d254a83484ba673))

- **timeline**: Shown directly in its room, wide layout on laptops
  ([#804](https://github.com/fhempy/fhempy/pull/804),
  [`1215779`](https://github.com/fhempy/fhempy/commit/1215779917e0a9549b413476834368478b6dc78c))


## v2.11.3 (2026-10-28)

### Bug Fixes

- **matter_bridge**: Understandable message when an app already opened pairing mode
  ([#800](https://github.com/fhempy/fhempy/pull/800),
  [`db53e7e`](https://github.com/fhempy/fhempy/commit/db53e7e5cd0a8d70916b52c4b80c024d942d48df))

- **timeline**: Popups can be closed on phones ([#793](https://github.com/fhempy/fhempy/pull/793),
  [`ccb5e55`](https://github.com/fhempy/fhempy/commit/ccb5e5511f07802657e4be412ffe7ce2daa5f4bf))

### Features

- **timeline**: Ignore completely button for hidden events
  ([#799](https://github.com/fhempy/fhempy/pull/799),
  [`20622c6`](https://github.com/fhempy/fhempy/commit/20622c616d2a5b07acd6e9f68889995e3885f34c))


## v2.11.2 (2026-10-27)

### Bug Fixes

- **mqtt_ha**: StateFormat shows the main function, battery only when low
  ([#790](https://github.com/fhempy/fhempy/pull/790),
  [`082eab8`](https://github.com/fhempy/fhempy/commit/082eab8f3306dc4431302e1f3ddb2f21b581f6e8))

### Features

- **timeline**: Device history popup, events only on change per click, unchanged curves folded away
  ([#791](https://github.com/fhempy/fhempy/pull/791),
  [`ca81a5f`](https://github.com/fhempy/fhempy/commit/ca81a5f897c7706754d61c950a32b9f5989b955e))

- **timeline**: Device links, events only on change per click, unchanged curves folded away
  ([#791](https://github.com/fhempy/fhempy/pull/791),
  [`ca81a5f`](https://github.com/fhempy/fhempy/commit/ca81a5f897c7706754d61c950a32b9f5989b955e))

- **timeline**: History of a device in a popup ([#791](https://github.com/fhempy/fhempy/pull/791),
  [`ca81a5f`](https://github.com/fhempy/fhempy/commit/ca81a5f897c7706754d61c950a32b9f5989b955e))

### Refactoring

- **mqtt_ha**: Smaller stateFormat helpers, icon constants
  ([#790](https://github.com/fhempy/fhempy/pull/790),
  [`082eab8`](https://github.com/fhempy/fhempy/commit/082eab8f3306dc4431302e1f3ddb2f21b581f6e8))

- **timeline**: No shadowed variable in the device popup
  ([#791](https://github.com/fhempy/fhempy/pull/791),
  [`ca81a5f`](https://github.com/fhempy/fhempy/commit/ca81a5f897c7706754d61c950a32b9f5989b955e))

### Testing

- **mqtt_ha**: Read the JSON files without changing $/ for FHEMWEB
  ([#790](https://github.com/fhempy/fhempy/pull/790),
  [`082eab8`](https://github.com/fhempy/fhempy/commit/082eab8f3306dc4431302e1f3ddb2f21b581f6e8))


## v2.11.1 (2026-10-27)

### Bug Fixes

- FHEM files of fhempy no longer get mode 000 on update
  ([#789](https://github.com/fhempy/fhempy/pull/789),
  [`3d22a1b`](https://github.com/fhempy/fhempy/commit/3d22a1bea41e92560a35159cae9e18f99babbf1e))


## v2.11.0 (2026-10-27)

### Bug Fixes

- **autodiscovery**: Link to the created device for residents and tags
  ([#785](https://github.com/fhempy/fhempy/pull/785),
  [`26d7481`](https://github.com/fhempy/fhempy/commit/26d74819614c94307e5a94ac103dec402ce367e7))

- **wienernetze_smartmeter**: Clear error when the portal returns no JSON
  ([#786](https://github.com/fhempy/fhempy/pull/786),
  [`f8b61ec`](https://github.com/fhempy/fhempy/commit/f8b61ecec2e4b7d80042ac90e0066dc85f8f557d))

### Documentation

- **timeline**: Screenshot in the module README ([#788](https://github.com/fhempy/fhempy/pull/788),
  [`ecb7a71`](https://github.com/fhempy/fhempy/commit/ecb7a71c4ff88f452a81cb1c71c6631e5de63bd8))

### Features

- **autodiscovery**: MQTT devices get alias, icon, model readings and event-on-change-reading
  ([#787](https://github.com/fhempy/fhempy/pull/787),
  [`a6619e6`](https://github.com/fhempy/fhempy/commit/a6619e6612afc1494f2a509efc051b25f3d09934))

- **timeline**: What happened at home as story per day
  ([#784](https://github.com/fhempy/fhempy/pull/784),
  [`58465c1`](https://github.com/fhempy/fhempy/commit/58465c1315058b3954f1a01a866e4b51aee005d2))


## v2.10.2 (2026-10-26)

### Bug Fixes

- FHEM files of fhempy are never lost, missing ones come back
  ([#768](https://github.com/fhempy/fhempy/pull/768),
  [`1b8809c`](https://github.com/fhempy/fhempy/commit/1b8809c9c409171cca5f89b785cf20452ae1e65f))

- Kia_hyundai uses hyundai_kia_connect_api 4.41.2 (Kia EU login)
  ([#778](https://github.com/fhempy/fhempy/pull/778),
  [`ee3d502`](https://github.com/fhempy/fhempy/commit/ee3d5025621f21422f53fad5074460fed96fbced))

- Lock fake tailscale state file in remote_access tests
  ([#773](https://github.com/fhempy/fhempy/pull/773),
  [`e7d63a8`](https://github.com/fhempy/fhempy/commit/e7d63a843adcffcc01a7eec2da68840b3f5dd01f))

- Miio accepts old device types like vacuum ([#776](https://github.com/fhempy/fhempy/pull/776),
  [`e5e6ad6`](https://github.com/fhempy/fhempy/commit/e5e6ad6d084b0395ee0655abf13fc88a9d5a626b))

- Remote_access reacts to logout during a running check
  ([#777](https://github.com/fhempy/fhempy/pull/777),
  [`695208b`](https://github.com/fhempy/fhempy/commit/695208b68dfd23d51ea6dcb1a6da399051ec533f))

- Show device overview on BindingsIo detail page again
  ([#780](https://github.com/fhempy/fhempy/pull/780),
  [`51bf1d9`](https://github.com/fhempy/fhempy/commit/51bf1d9f45bf320d2d2db2581be5e4dc2a646d0a))

- **autodiscovery**: Set up MQTT devices like Home Assistant
  ([#781](https://github.com/fhempy/fhempy/pull/781),
  [`d89beee`](https://github.com/fhempy/fhempy/commit/d89beee5a37dc2d0de341ee496bf7f5f3129aa0a))

- **push**: Show why the device page can't load instead of Loading...
  ([#768](https://github.com/fhempy/fhempy/pull/768),
  [`1b8809c`](https://github.com/fhempy/fhempy/commit/1b8809c9c409171cca5f89b785cf20452ae1e65f))

### Features

- **autodiscovery**: Link to the created device ([#782](https://github.com/fhempy/fhempy/pull/782),
  [`1097e3e`](https://github.com/fhempy/fhempy/commit/1097e3ed51d55de0138715e12ff44446f2d575ac))

- **matter**: Attr test_dcl to pair devices with test certificates
  ([#779](https://github.com/fhempy/fhempy/pull/779),
  [`54f6aad`](https://github.com/fhempy/fhempy/commit/54f6aada00e9cd840b1448f0f6cfc8c744963a76))

- **mqtt_ha**: Thermostats, covers, fans, locks and sirens like Home Assistant
  ([#783](https://github.com/fhempy/fhempy/pull/783),
  [`0328efc`](https://github.com/fhempy/fhempy/commit/0328efc46b0b026afec18c206e20cbe3c4145f6b))

### Refactoring

- No nested ternary in the created tile ([#782](https://github.com/fhempy/fhempy/pull/782),
  [`1097e3e`](https://github.com/fhempy/fhempy/commit/1097e3ed51d55de0138715e12ff44446f2d575ac))

### Testing

- Attr and set return an empty string on success ([#781](https://github.com/fhempy/fhempy/pull/781),
  [`d89beee`](https://github.com/fhempy/fhempy/commit/d89beee5a37dc2d0de341ee496bf7f5f3129aa0a))


## v2.10.1 (2026-10-25)

### Bug Fixes

- Silence httpx request log on INFO level ([#764](https://github.com/fhempy/fhempy/pull/764),
  [`8f73dea`](https://github.com/fhempy/fhempy/commit/8f73dea8962ecccbf11460c460fbba53c246baea))

- **autodiscovery**: KeyError status and active scan without passive support
  ([#763](https://github.com/fhempy/fhempy/pull/763),
  [`86c7b0c`](https://github.com/fhempy/fhempy/commit/86c7b0cda434b7aa72438f687ae59d02f80cd3b2))

### Features

- Install modules button on the BindingsIo detail page
  ([#765](https://github.com/fhempy/fhempy/pull/765),
  [`8eb7c0f`](https://github.com/fhempy/fhempy/commit/8eb7c0f341af04184a246d7f13ace6d696bc312d))

- **autodiscovery**: Offer every new MQTT device from Home Assistant discovery
  ([#767](https://github.com/fhempy/fhempy/pull/767),
  [`8e270e1`](https://github.com/fhempy/fhempy/commit/8e270e10e0eed46b48ea237f14cd03ea61b89c46))

- **autodiscovery**: Warning with command when BlueZ runs without --experimental
  ([#766](https://github.com/fhempy/fhempy/pull/766),
  [`420c01e`](https://github.com/fhempy/fhempy/commit/420c01e421fadbc08d435d3fc79275670e7f8919))


## v2.10.0 (2026-10-25)

### Features

- Autodiscovery module ([#758](https://github.com/fhempy/fhempy/pull/758),
  [`d1ebf35`](https://github.com/fhempy/fhempy/commit/d1ebf351c8d9b1afe954ea8b95dff5775da1fd3b))

- Mantra_ble brightness and color temperature ([#759](https://github.com/fhempy/fhempy/pull/759),
  [`b5e3fcb`](https://github.com/fhempy/fhempy/commit/b5e3fcb6c45fb2ffd226098efbff1eada9c43ded))

- **push**: Messages of the last 7 days on the device page
  ([#760](https://github.com/fhempy/fhempy/pull/760),
  [`dd6dfc6`](https://github.com/fhempy/fhempy/commit/dd6dfc6cecae1f800258ac3e3c542889d629e67c))


## v2.9.1 (2026-10-25)

### Bug Fixes

- Release D-Bus connection after Bluetooth reconnect
  ([#762](https://github.com/fhempy/fhempy/pull/762),
  [`d2b6458`](https://github.com/fhempy/fhempy/commit/d2b645811271da6d59ad5174cf7cb14bbc2e4d32))


## v2.9.0 (2026-10-24)

### Bug Fixes

- Dlna_dmr set commands while renderer is offline
  ([#752](https://github.com/fhempy/fhempy/pull/752),
  [`42e73a4`](https://github.com/fhempy/fhempy/commit/42e73a4c1e81b3b13df86d43bb3699f37375675a))

- Erelax_vaillant set commands before login ([#756](https://github.com/fhempy/fhempy/pull/756),
  [`9647dc9`](https://github.com/fhempy/fhempy/commit/9647dc9e28ba13d5bfd1b91a5b4037ee60562489))

- Goodwe set operation_mode before inverter is connected
  ([#754](https://github.com/fhempy/fhempy/pull/754),
  [`ff3eca0`](https://github.com/fhempy/fhempy/commit/ff3eca0a88b43e22189e25675b3481e86032f418))

- Googlecast set without connection, keep reconnect alive
  ([#750](https://github.com/fhempy/fhempy/pull/750),
  [`a739d5a`](https://github.com/fhempy/fhempy/commit/a739d5a741840b7886ff6337aa362c8f94bcfbf3))

- Gree_climate set commands while air conditioner is not found
  ([#753](https://github.com/fhempy/fhempy/pull/753),
  [`9a5205d`](https://github.com/fhempy/fhempy/commit/9a5205d2016cb5b6ace8bbdb4af28fb989cd01af))

- Kia_hyundai car commands before first update ([#751](https://github.com/fhempy/fhempy/pull/751),
  [`73086a9`](https://github.com/fhempy/fhempy/commit/73086a9692e5a3a00be0bc9368dae98ad056d721))

- Nefit set commands without connection ([#757](https://github.com/fhempy/fhempy/pull/757),
  [`50b807a`](https://github.com/fhempy/fhempy/commit/50b807ad07bea2c335f66cb9d6c7146c58cec6c4))

- Zappi set commands without connected zappi ([#755](https://github.com/fhempy/fhempy/pull/755),
  [`fc054d2`](https://github.com/fhempy/fhempy/commit/fc054d210b0c45a6328f54eb693ed6ba93efb6b6))

- **homekit**: Set commands for characteristics without description
  ([#746](https://github.com/fhempy/fhempy/pull/746),
  [`6a0e1d9`](https://github.com/fhempy/fhempy/commit/6a0e1d936eab6bb073342e1eb7e8d6b3c520ba6c))

- **system_update**: Helper passes only apt's own package names to apt
  ([#749](https://github.com/fhempy/fhempy/pull/749),
  [`1edbc58`](https://github.com/fhempy/fhempy/commit/1edbc58c6de213b61e989af5e48194b0d98a4251))

- **system_update**: SonarCloud findings ([#749](https://github.com/fhempy/fhempy/pull/749),
  [`1edbc58`](https://github.com/fhempy/fhempy/commit/1edbc58c6de213b61e989af5e48194b0d98a4251))

- **zigbee2mqtt**: Keep existing configuration.yaml on reinstall
  ([#747](https://github.com/fhempy/fhempy/pull/747),
  [`9a93fcf`](https://github.com/fhempy/fhempy/commit/9a93fcf53dfc2caa269976c937e22f44cf0a9a7f))

- **zigbee2mqtt**: Write default configuration outside the event loop
  ([#747](https://github.com/fhempy/fhempy/pull/747),
  [`9a93fcf`](https://github.com/fhempy/fhempy/commit/9a93fcf53dfc2caa269976c937e22f44cf0a9a7f))

### Features

- **system_update**: New module keeps the Raspberry Pi up to date safely
  ([#749](https://github.com/fhempy/fhempy/pull/749),
  [`1edbc58`](https://github.com/fhempy/fhempy/commit/1edbc58c6de213b61e989af5e48194b0d98a4251))


## v2.8.1 (2026-10-23)


## v2.8.0 (2026-10-23)

### Features

- Remove aktionsfinder module ([#743](https://github.com/fhempy/fhempy/pull/743),
  [`63102f3`](https://github.com/fhempy/fhempy/commit/63102f3f56bf568563fde1fe48fa630b8f8e9fe4))

- **push**: Push notifications to phones and tablets (replaces Pushbullet)
  ([#744](https://github.com/fhempy/fhempy/pull/744),
  [`6ca3a52`](https://github.com/fhempy/fhempy/commit/6ca3a52eac787b843e1b92aae2e000312a9b036d))

- **push**: Push notifications to phones and tablets, replaces Pushbullet
  ([#744](https://github.com/fhempy/fhempy/pull/744),
  [`6ca3a52`](https://github.com/fhempy/fhempy/commit/6ca3a52eac787b843e1b92aae2e000312a9b036d))


## v2.7.3 (2026-10-23)

### Bug Fixes

- Miio install on Python 3.13 without compiler ([#742](https://github.com/fhempy/fhempy/pull/742),
  [`700dd77`](https://github.com/fhempy/fhempy/commit/700dd775954a4904b979f9dcc51aea1879cc38e5))


## v2.7.2 (2026-10-23)

### Bug Fixes

- Remote_access websocket of ESPHome Device Builder
  ([#741](https://github.com/fhempy/fhempy/pull/741),
  [`f6a3bb5`](https://github.com/fhempy/fhempy/commit/f6a3bb51fe230033ee2c379ff0f032a64d3e0f9d))


## v2.7.1 (2026-10-23)

### Features

- **remote_access**: ESPHome, Zigbee2MQTT and other weblinks via the remote access
  ([#740](https://github.com/fhempy/fhempy/pull/740),
  [`19bce6a`](https://github.com/fhempy/fhempy/commit/19bce6aa2b26832319f83bf668054fc1b65d9192))


## v2.7.0 (2026-10-23)

### Bug Fixes

- Eq3bt empty readings, Bluetooth recovery permission hint, README module list
  ([#735](https://github.com/fhempy/fhempy/pull/735),
  [`95e2bc1`](https://github.com/fhempy/fhempy/commit/95e2bc16aabe3164afa1bb404a725bee3b5120eb))

- LoadCatalog doesn't use the result of the callback
  ([#736](https://github.com/fhempy/fhempy/pull/736),
  [`199f556`](https://github.com/fhempy/fhempy/commit/199f5564e8b28b84bea87ee0fca8e0f5142c3b6e))

- Pr-tester copies changed www/fhempy files and updates itself
  ([#739](https://github.com/fhempy/fhempy/pull/739),
  [`cfe7fa8`](https://github.com/fhempy/fhempy/commit/cfe7fa824b4610115a192afa21f6d68483bf7b4c))

- Pr-tester splits www file selection to keep complexity low
  ([#739](https://github.com/fhempy/fhempy/pull/739),
  [`cfe7fa8`](https://github.com/fhempy/fhempy/commit/cfe7fa824b4610115a192afa21f6d68483bf7b4c))

- Pr-tester takes restored paths from disk, restarts with validated args
  ([#739](https://github.com/fhempy/fhempy/pull/739),
  [`cfe7fa8`](https://github.com/fhempy/fhempy/commit/cfe7fa824b4610115a192afa21f6d68483bf7b4c))

- Sonar findings (pkg_installer unchanged, smaller build function)
  ([#736](https://github.com/fhempy/fhempy/pull/736),
  [`199f556`](https://github.com/fhempy/fhempy/commit/199f5564e8b28b84bea87ee0fca8e0f5142c3b6e))

- **github_backup**: Retry uploads with current sha on HTTP 409
  ([#737](https://github.com/fhempy/fhempy/pull/737),
  [`9ac74c6`](https://github.com/fhempy/fhempy/commit/9ac74c609670fec498abe680aa514db3bde6562b))

### Documentation

- Add mantra_ble to Bluetooth section of README ([#732](https://github.com/fhempy/fhempy/pull/732),
  [`e27354d`](https://github.com/fhempy/fhempy/commit/e27354d359da074dc53e30cc60af28b3e706db26))

### Features

- Module installer tiles come from the manifest.json of each module
  ([#736](https://github.com/fhempy/fhempy/pull/736),
  [`199f556`](https://github.com/fhempy/fhempy/commit/199f5564e8b28b84bea87ee0fca8e0f5142c3b6e))

- Module installer tiles from the manifest.json of each module
  ([#736](https://github.com/fhempy/fhempy/pull/736),
  [`199f556`](https://github.com/fhempy/fhempy/commit/199f5564e8b28b84bea87ee0fca8e0f5142c3b6e))

- **remote_access**: FHEM on the phone from anywhere via Tailscale Funnel
  ([#738](https://github.com/fhempy/fhempy/pull/738),
  [`427a8ef`](https://github.com/fhempy/fhempy/commit/427a8ef600b382000eb9699415f7b4a6952a6140))

### Testing

- Stub eq3bt bluetooth imports in reading test ([#735](https://github.com/fhempy/fhempy/pull/735),
  [`95e2bc1`](https://github.com/fhempy/fhempy/commit/95e2bc16aabe3164afa1bb404a725bee3b5120eb))


## v2.6.1 (2026-10-22)

### Features

- Tuya dialog with the found devices after the scan, click creates them
  ([#731](https://github.com/fhempy/fhempy/pull/731),
  [`3c50c82`](https://github.com/fhempy/fhempy/commit/3c50c8228987ee13f5b5b044fa30053b5720a642))


## v2.6.0 (2026-10-22)

### Documentation

- Simpler architecture diagram in README ([#728](https://github.com/fhempy/fhempy/pull/728),
  [`379927d`](https://github.com/fhempy/fhempy/commit/379927d9ecc57a071e45e91459ca9728deb6f4a9))

### Features

- Module installer in FHEMWEB, button + Install modules at the local fhempy
  ([#730](https://github.com/fhempy/fhempy/pull/730),
  [`4be4891`](https://github.com/fhempy/fhempy/commit/4be48914e88e85ba23c94fa7c63a089190f659f9))

- Super simple installation of fhempy in FHEM and on peers
  ([#729](https://github.com/fhempy/fhempy/pull/729),
  [`9aff854`](https://github.com/fhempy/fhempy/commit/9aff8542c42cfe2f9f762803366dcd0fa15b2cec))

- Update installs and reloads the FHEM modules, autoUpdate attribute
  ([#727](https://github.com/fhempy/fhempy/pull/727),
  [`be73031`](https://github.com/fhempy/fhempy/commit/be7303182271c690d4f5e628bc2b10e487c0c635))


## v2.5.1 (2026-10-21)

### Bug Fixes

- Show a running fhempy update in FHEMWEB, devStateIcon only set once
  ([#723](https://github.com/fhempy/fhempy/pull/723),
  [`8c98f8e`](https://github.com/fhempy/fhempy/commit/8c98f8e81dd557fd3532eb0d7c0cc4ce980bc63e))

- **scooter**: Drop a stale BlueZ connection so the scooter is found again
  ([#726](https://github.com/fhempy/fhempy/pull/726),
  [`1ead7ad`](https://github.com/fhempy/fhempy/commit/1ead7ad4932c51c2b3bbf0a01c77f0403fd91942))


## v2.5.0 (2026-10-20)

### Bug Fixes

- Drop stale BlueZ connections so Bluetooth devices are found again
  ([#722](https://github.com/fhempy/fhempy/pull/722),
  [`68c3faf`](https://github.com/fhempy/fhempy/commit/68c3fafd359c07428d8745e137da0992ef0a2b10))

- **deps**: Update libraries (greeclimate 3.5.3, pyTibber 0.39, httpx 0.28.1, kia 4.38.1, ...)
  ([#720](https://github.com/fhempy/fhempy/pull/720),
  [`f0a431a`](https://github.com/fhempy/fhempy/commit/f0a431a9b80d1aa0d24dab0a1c9660cfc7604a45))

- **deps**: Update libraries (greeclimate, pyTibber, httpx, kia, websockets, ...)
  ([#720](https://github.com/fhempy/fhempy/pull/720),
  [`f0a431a`](https://github.com/fhempy/fhempy/commit/f0a431a9b80d1aa0d24dab0a1c9660cfc7604a45))

- **scooter**: Reconnect after switching the scooter off and on with keep_connected
  ([#719](https://github.com/fhempy/fhempy/pull/719),
  [`02fd5ab`](https://github.com/fhempy/fhempy/commit/02fd5ab3e8013d5b4a6d7cbde9206a05bfb95a1b))

### Features

- Add mantra_ble module to control mAntra ceiling fan lamps
  ([#721](https://github.com/fhempy/fhempy/pull/721),
  [`037d8c6`](https://github.com/fhempy/fhempy/commit/037d8c602459665a86263107182f6b026d96c37c))

### Testing

- **gree_climate**: Simulate bound session for greeclimate 3.5
  ([#720](https://github.com/fhempy/fhempy/pull/720),
  [`f0a431a`](https://github.com/fhempy/fhempy/commit/f0a431a9b80d1aa0d24dab0a1c9660cfc7604a45))


## v2.4.1 (2026-10-20)

### Bug Fixes

- Keep a working PyGObject and explain missing build packages
  ([#717](https://github.com/fhempy/fhempy/pull/717),
  [`ce779cd`](https://github.com/fhempy/fhempy/commit/ce779cd5ad4325cee77582fa90526f15fcfd5342))

- New fhempy devices use the local BindingsIo, IODev selectable
  ([#718](https://github.com/fhempy/fhempy/pull/718),
  [`eb28396`](https://github.com/fhempy/fhempy/commit/eb283967158d252f28b5f5b7457ad47efccc9822))


## v2.4.0 (2026-10-20)

### Bug Fixes

- Bump pycparser 3.11 and pycares 5.2.1 in lock ([#714](https://github.com/fhempy/fhempy/pull/714),
  [`00c489a`](https://github.com/fhempy/fhempy/commit/00c489a25e766615535cda94d7e393cbec3c378b))

- Remove release party, keep the log banner ([#713](https://github.com/fhempy/fhempy/pull/713),
  [`2b7ecec`](https://github.com/fhempy/fhempy/commit/2b7ecec2eb9d6420815166f9e660ea1b5afe82e0))

- Scooter stays bound to the first scooter found, remove set search
  ([#712](https://github.com/fhempy/fhempy/pull/712),
  [`f4ff3d2`](https://github.com/fhempy/fhempy/commit/f4ff3d262562c57dfab8490ff26323ffd3189dce))

- **kia_hyundai**: Define returns None in Pleos mode
  ([#716](https://github.com/fhempy/fhempy/pull/716),
  [`168c6f0`](https://github.com/fhempy/fhempy/commit/168c6f06e06f1243f6a62e3a36ff12f13c19415e))

- **kia_hyundai**: No generic exceptions in Pleos mode
  ([#716](https://github.com/fhempy/fhempy/pull/716),
  [`168c6f0`](https://github.com/fhempy/fhempy/commit/168c6f06e06f1243f6a62e3a36ff12f13c19415e))

- **volvo**: SonarCloud findings (https upgrade via yarl, sync set handlers)
  ([#714](https://github.com/fhempy/fhempy/pull/714),
  [`00c489a`](https://github.com/fhempy/fhempy/commit/00c489a25e766615535cda94d7e393cbec3c378b))

### Features

- Bmw module for BMW and MINI cars via official BMW CarData
  ([#715](https://github.com/fhempy/fhempy/pull/715),
  [`3558457`](https://github.com/fhempy/fhempy/commit/35584574c73205b1c156f1912e6c125007e8ea3d))

- Scooter keep_connected attribute, address reading and confirmed scooter binding
  ([#712](https://github.com/fhempy/fhempy/pull/712),
  [`f4ff3d2`](https://github.com/fhempy/fhempy/commit/f4ff3d262562c57dfab8490ff26323ffd3189dce))

- Scooter keep_connected attribute, address reading, bound to first scooter
  ([#712](https://github.com/fhempy/fhempy/pull/712),
  [`f4ff3d2`](https://github.com/fhempy/fhempy/commit/f4ff3d262562c57dfab8490ff26323ffd3189dce))

- **kia_hyundai**: Official Pleos Vehicle Data API (EU Data Act)
  ([#716](https://github.com/fhempy/fhempy/pull/716),
  [`168c6f0`](https://github.com/fhempy/fhempy/commit/168c6f06e06f1243f6a62e3a36ff12f13c19415e))

- **volvo**: Use volvocarsapi and the new Volvo ID login with one-time password
  ([#714](https://github.com/fhempy/fhempy/pull/714),
  [`00c489a`](https://github.com/fhempy/fhempy/commit/00c489a25e766615535cda94d7e393cbec3c378b))

- **volvo**: Volvocarsapi and Volvo ID login with one-time password
  ([#714](https://github.com/fhempy/fhempy/pull/714),
  [`00c489a`](https://github.com/fhempy/fhempy/commit/00c489a25e766615535cda94d7e393cbec3c378b))

### Testing

- Expect devStateIcon 1.3.0 ([#713](https://github.com/fhempy/fhempy/pull/713),
  [`2b7ecec`](https://github.com/fhempy/fhempy/commit/2b7ecec2eb9d6420815166f9e660ea1b5afe82e0))

- **volvo**: Wrong one-time password state ([#714](https://github.com/fhempy/fhempy/pull/714),
  [`00c489a`](https://github.com/fhempy/fhempy/commit/00c489a25e766615535cda94d7e393cbec3c378b))


## v2.3.0 (2026-10-20)

### Features

- Scooter module for Xiaomi and Ninebot e-scooters via Bluetooth
  ([#711](https://github.com/fhempy/fhempy/pull/711),
  [`ba06741`](https://github.com/fhempy/fhempy/commit/ba06741650ff47b00a04f6679cf98adeb5ca63b2))


## v2.2.2 (2026-10-19)

### Bug Fixes

- Install PyGObject 3.54 on Debian Trixie (girepository-2.0)
  ([#710](https://github.com/fhempy/fhempy/pull/710),
  [`f3d1c69`](https://github.com/fhempy/fhempy/commit/f3d1c69c692aa9068b260a3232597a86be60f7e2))


## v2.2.1 (2026-10-19)

### Bug Fixes

- **github_backup**: Skip temporary files and files that vanished before upload
  ([#708](https://github.com/fhempy/fhempy/pull/708),
  [`249635c`](https://github.com/fhempy/fhempy/commit/249635c5b605a124b3313359c4e518c517fe841f))

### Features

- **googlecast**: Long announcements, speakDisplay and fhempy icon
  ([#706](https://github.com/fhempy/fhempy/pull/706),
  [`127d171`](https://github.com/fhempy/fhempy/commit/127d17165b0a2a18e0b72222813b24daf3162505))

- **mcp_server**: Set attributes of the AI's own automations
  ([#707](https://github.com/fhempy/fhempy/pull/707),
  [`a1515ab`](https://github.com/fhempy/fhempy/commit/a1515abde27de948e3cccb327fa438a0f31eec9c))


## v2.2.0 (2026-10-18)

### Bug Fixes

- Render Markdown help and show Set replies in FHEMWEB dialogs
  ([#698](https://github.com/fhempy/fhempy/pull/698),
  [`ff0cdc5`](https://github.com/fhempy/fhempy/commit/ff0cdc5c28bbbe0d8f2eaff65d00d506ca7ae0f1))

- **binding**: Add command help anchors and keep version choices in helper
  ([`abe1e1b`](https://github.com/fhempy/fhempy/commit/abe1e1b443a63a84e0da2797a738c31d04dfef02))

- **BindingsIo**: Retry the connection while the state shows "Installing fhempy"
  ([#701](https://github.com/fhempy/fhempy/pull/701),
  [`f8a4f39`](https://github.com/fhempy/fhempy/commit/f8a4f39bfc6d4ccba9ca20d82403683b874212a0))

- **fusionsolar**: Reconnect after server outage or expired session
  ([#705](https://github.com/fhempy/fhempy/pull/705),
  [`be30f3a`](https://github.com/fhempy/fhempy/commit/be30f3a942d262eb2ec8b80647ce37e2054c5d1d))

- **fusionsolar**: Wait longer when FusionSolar requires a captcha
  ([#705](https://github.com/fhempy/fhempy/pull/705),
  [`be30f3a`](https://github.com/fhempy/fhempy/commit/be30f3a942d262eb2ec8b80647ce37e2054c5d1d))

- **test**: End 01_update.t with exit(0)
  ([`fd2730f`](https://github.com/fhempy/fhempy/commit/fd2730f076161869f805ba5901356c9b9594882c))

### Documentation

- Complete module links in README ([#699](https://github.com/fhempy/fhempy/pull/699),
  [`b8d3043`](https://github.com/fhempy/fhempy/commit/b8d30436c5e9dc450dc9937baf6e6fefe1acc6be))

### Features

- Catch event loop blockades in tests and lint ([#695](https://github.com/fhempy/fhempy/pull/695),
  [`5f0ad27`](https://github.com/fhempy/fhempy/commit/5f0ad27dd67ad306243c5fe9cd3a5def168d07d2))

- Write esphome and zigbee2mqtt output to own log files
  ([#696](https://github.com/fhempy/fhempy/pull/696),
  [`aca8d22`](https://github.com/fhempy/fhempy/commit/aca8d22f5cc23295669879de2e9efe7f05043a23))

- **binding**: Add manual update checks and version selection
  ([`c01c877`](https://github.com/fhempy/fhempy/commit/c01c8777c50d85b467e4ac644a6845f2a8c79ecf))

- **helloworld**: Demonstrate Define validation and Get commands
  ([#697](https://github.com/fhempy/fhempy/pull/697),
  [`3b99423`](https://github.com/fhempy/fhempy/commit/3b9942305b9370e50964408bf8efcbf0960de760))

- **mcp_server**: Control FHEM with AI apps via MCP
  ([#704](https://github.com/fhempy/fhempy/pull/704),
  [`adea501`](https://github.com/fhempy/fhempy/commit/adea5012280a9082e8e5ad68d23adcdb4485d7fe))


## v2.1.4 (2026-10-17)

### Bug Fixes

- **tuya**: Request power/current/voltage values periodically again
  ([#694](https://github.com/fhempy/fhempy/pull/694),
  [`85319db`](https://github.com/fhempy/fhempy/commit/85319db164c6aa104610604db6f170717663c51e))


## v2.1.3 (2026-10-17)

### Bug Fixes

- **arp_presence**: Preserve presence on restart and isolate query timeouts
  ([`c72ecce`](https://github.com/fhempy/fhempy/commit/c72eccef3dfc90d3bb2856f166fd6e67e92fd640))

- **arp_presence**: Split Netlink reader into focused helpers
  ([#688](https://github.com/fhempy/fhempy/pull/688),
  [`7f1504c`](https://github.com/fhempy/fhempy/commit/7f1504cbdc3262ffc40789794721e908fb2eb1e0))

- **arp_presence**: Validate Define arguments before redefining
  ([#690](https://github.com/fhempy/fhempy/pull/690),
  [`e62ca21`](https://github.com/fhempy/fhempy/commit/e62ca21caae62b1e45547338bd7688e50fa399fd))

### Features

- **binding**: Add optional Define argument validation
  ([#690](https://github.com/fhempy/fhempy/pull/690),
  [`e62ca21`](https://github.com/fhempy/fhempy/commit/e62ca21caae62b1e45547338bd7688e50fa399fd))

- **binding**: Add optional Define argument validation
  ([#689](https://github.com/fhempy/fhempy/pull/689),
  [`a524682`](https://github.com/fhempy/fhempy/commit/a524682a441982c73eb64133e7cb375d9c40bbbc))

- **generic**: Add configurable get commands and FHEMWEB help
  ([`e389c9e`](https://github.com/fhempy/fhempy/commit/e389c9e08c1ccdc5779b8dc2c5cd9d2bb7e0c768))

### Refactoring

- **arp_presence**: Fix SonarQube's "brain overload"
  ([#690](https://github.com/fhempy/fhempy/pull/690),
  [`e62ca21`](https://github.com/fhempy/fhempy/commit/e62ca21caae62b1e45547338bd7688e50fa399fd))

- **arp_presence**: Share Define argument validation
  ([#690](https://github.com/fhempy/fhempy/pull/690),
  [`e62ca21`](https://github.com/fhempy/fhempy/commit/e62ca21caae62b1e45547338bd7688e50fa399fd))


## v2.1.2 (2026-10-17)

### Bug Fixes

- **homekit**: Close the connection when pair-verify fails
  ([#687](https://github.com/fhempy/fhempy/pull/687),
  [`4b8209e`](https://github.com/fhempy/fhempy/commit/4b8209ea12001fbf0cae9574cb8785b2ff2eebd5))


## v2.1.1 (2026-10-17)

### Bug Fixes

- **homekit**: Set on sent off to the device, show new value at once
  ([#685](https://github.com/fhempy/fhempy/pull/685),
  [`5587e9a`](https://github.com/fhempy/fhempy/commit/5587e9a8f85155744ae35a6b9614293f08547310))


## v2.1.0 (2026-10-16)

### Bug Fixes

- **fusionsolar**: Fixed update interval, configurable via interval attribute
  ([#678](https://github.com/fhempy/fhempy/pull/678),
  [`c8ce64d`](https://github.com/fhempy/fhempy/commit/c8ce64db181b20cebc7a26e7dd4134cbc2b6f056))

- **kia_hyundai**: Update hyundai_kia_connect_api to 4.36.1
  ([#679](https://github.com/fhempy/fhempy/pull/679),
  [`d654055`](https://github.com/fhempy/fhempy/commit/d654055d9141d7248f22df0f2f693cb43e8ac478))

### Features

- **matter_bridge**: Use FHEM devices in Apple Home, Google Home and Alexa
  ([#680](https://github.com/fhempy/fhempy/pull/680),
  [`15e7fcd`](https://github.com/fhempy/fhempy/commit/15e7fcda0d14526596d2d3d30d04f08868ff11a4))


## v2.0.0 (2026-10-16)

### Bug Fixes

- Pr-tester only uses validated names for paths and the sudo call
  ([#668](https://github.com/fhempy/fhempy/pull/668),
  [`b66002e`](https://github.com/fhempy/fhempy/commit/b66002ec321519772e75eaccd9dfddcdf80aa216))

- Pr-tester runs uv from the fhempy directory ([#675](https://github.com/fhempy/fhempy/pull/675),
  [`4995178`](https://github.com/fhempy/fhempy/commit/49951784fd07f2e15d1102d0660a2af3e696ec84))

### Documentation

- Show Matter support prominently in README ([#667](https://github.com/fhempy/fhempy/pull/667),
  [`fc0bbae`](https://github.com/fhempy/fhempy/commit/fc0bbae74f8dd8a37b0a4e494b236ff10f1e96af))

### Features

- Add tools/pr-tester.py to test pull requests on a running system
  ([#668](https://github.com/fhempy/fhempy/pull/668),
  [`b66002e`](https://github.com/fhempy/fhempy/commit/b66002ec321519772e75eaccd9dfddcdf80aa216))

- Github_backup clear readings, back up uniqueID and Matter data
  ([#669](https://github.com/fhempy/fhempy/pull/669),
  [`3026197`](https://github.com/fhempy/fhempy/commit/3026197ca27051d961a21a087ee945b01fc30f8e))

- Matter module to control Matter devices from FHEM
  ([#666](https://github.com/fhempy/fhempy/pull/666),
  [`a52afab`](https://github.com/fhempy/fhempy/commit/a52afabacb54fa3cf672e997d673dfd2d3423835))

- **matter**: Show FHEM as controller name in other apps, prominent Matter badge
  ([#677](https://github.com/fhempy/fhempy/pull/677),
  [`27b9c4c`](https://github.com/fhempy/fhempy/commit/27b9c4ccf786554e1c22674397a2a2f4a89b2e73))


## v1.0.3 (2026-10-15)

### Bug Fixes

- **github_backup**: Don't block the event loop during uploads
  ([#665](https://github.com/fhempy/fhempy/pull/665),
  [`030b277`](https://github.com/fhempy/fhempy/commit/030b2770bc98e7007f7876852528aa5c785b870f))

- **github_backup**: Don't block the event loop while uploading big files
  ([#665](https://github.com/fhempy/fhempy/pull/665),
  [`030b277`](https://github.com/fhempy/fhempy/commit/030b2770bc98e7007f7876852528aa5c785b870f))

- **github_backup**: Mark git blob sha1 as non-security for Sonar
  ([#665](https://github.com/fhempy/fhempy/pull/665),
  [`030b277`](https://github.com/fhempy/fhempy/commit/030b2770bc98e7007f7876852528aa5c785b870f))


## v1.0.2 (2026-10-15)

### Bug Fixes

- Don't freeze FHEM for 60s/3s per command when the fhempy peer hangs
  ([#661](https://github.com/fhempy/fhempy/pull/661),
  [`79266ac`](https://github.com/fhempy/fhempy/commit/79266ac98e047090949986ad057338e3d415590c))

- Don't keep FHEM blocked while a set waits for its device
  ([#664](https://github.com/fhempy/fhempy/pull/664),
  [`4754da9`](https://github.com/fhempy/fhempy/commit/4754da944dc2f959f0da559d1ec6f9036bfc903a))

- Keep FHEM responsive while fhempy (re)connects ([#662](https://github.com/fhempy/fhempy/pull/662),
  [`44cda2f`](https://github.com/fhempy/fhempy/commit/44cda2f2dbfbfddd421e8143bd44872a8623b95a))

- Track background sets via FhemModule.track_async_task
  ([#664](https://github.com/fhempy/fhempy/pull/664),
  [`4754da9`](https://github.com/fhempy/fhempy/commit/4754da944dc2f959f0da559d1ec6f9036bfc903a))

### Features

- Log where fhempy's event loop is blocked ([#663](https://github.com/fhempy/fhempy/pull/663),
  [`3645d2e`](https://github.com/fhempy/fhempy/commit/3645d2e403502f290ad508f93120e55865a465c1))


## v1.0.1 (2026-10-15)

### Bug Fixes

- Show the FHEMWEB balloon (devStateIcon 1.2.0) after every 1.0.x update
  ([#660](https://github.com/fhempy/fhempy/pull/660),
  [`2208aa1`](https://github.com/fhempy/fhempy/commit/2208aa193290f1d8d073e1fdcd86f3279b07c52e))


## v1.0.0 (2026-10-15)

### Features

- Release banner and FHEMWEB balloon on the first start of a new major version
  ([#657](https://github.com/fhempy/fhempy/pull/657),
  [`a45d359`](https://github.com/fhempy/fhempy/commit/a45d359fa35890d2bec688948ed09f119dd74328))


## v0.1.790 (2026-10-15)

### Bug Fixes

- **dlna_dmr**: Start event server with current async-upnp-client API
  ([#659](https://github.com/fhempy/fhempy/pull/659),
  [`4c2809b`](https://github.com/fhempy/fhempy/commit/4c2809b66392d6afc8c5cdd43683410690c98993))


## v0.1.789 (2026-10-15)

### Bug Fixes

- Log recurring errors once and handle module exceptions cleanly
  ([#658](https://github.com/fhempy/fhempy/pull/658),
  [`3debb7e`](https://github.com/fhempy/fhempy/commit/3debb7ec404de115479bab84c83c5e7e0fb181fe))


## v0.1.788 (2026-10-15)

### Bug Fixes

- Umlauts between FHEM and fhempy, thread pool starvation, JSON fallbacks
  ([#656](https://github.com/fhempy/fhempy/pull/656),
  [`933f692`](https://github.com/fhempy/fhempy/commit/933f692bcba01fd67d3f24f763e35853f24bf2cb))

- Umlauts between FHEM and fhempy, thread pool starvation, orjson with fallback
  ([#656](https://github.com/fhempy/fhempy/pull/656),
  [`933f692`](https://github.com/fhempy/fhempy/commit/933f692bcba01fd67d3f24f763e35853f24bf2cb))

- **generic**: Safe event loop retrieval in FhemModule and async test
  ([#653](https://github.com/fhempy/fhempy/pull/653),
  [`2d5b3ae`](https://github.com/fhempy/fhempy/commit/2d5b3ae9008af122613834bfe8212bec0f94b2f6))

- **pkg_installer**: Install missing packages when the manifest is cached
  ([#655](https://github.com/fhempy/fhempy/pull/655),
  [`b7f0c85`](https://github.com/fhempy/fhempy/commit/b7f0c85d0da9c08a631721e8ec6361f42e9e0c45))

### Chores

- Bump pycares and multidict in lock, CI pip crashes on downgrade
  ([#656](https://github.com/fhempy/fhempy/pull/656),
  [`933f692`](https://github.com/fhempy/fhempy/commit/933f692bcba01fd67d3f24f763e35853f24bf2cb))

### Performance Improvements

- Add Cpanel::JSON::XS docs & notification, adopt orjson on Python side
  ([#654](https://github.com/fhempy/fhempy/pull/654),
  [`fcffa6e`](https://github.com/fhempy/fhempy/commit/fcffa6e849023821b43cd5976d1bf65c9db652d4))

- Cache module README html and eliminate redundant Perl utf-8 encoding
  ([#653](https://github.com/fhempy/fhempy/pull/653),
  [`2d5b3ae`](https://github.com/fhempy/fhempy/commit/2d5b3ae9008af122613834bfe8212bec0f94b2f6))

- Dependency caching, O(1) queue checks, and amortized message cleanup
  ([#655](https://github.com/fhempy/fhempy/pull/655),
  [`b7f0c85`](https://github.com/fhempy/fhempy/commit/b7f0c85d0da9c08a631721e8ec6361f42e9e0c45))

- Use orjson for websocket messages, json as fallback
  ([#656](https://github.com/fhempy/fhempy/pull/656),
  [`933f692`](https://github.com/fhempy/fhempy/commit/933f692bcba01fd67d3f24f763e35853f24bf2cb))

- **bindingsio**: Fast-path decode_json with pure-perl fallback
  ([#654](https://github.com/fhempy/fhempy/pull/654),
  [`fcffa6e`](https://github.com/fhempy/fhempy/commit/fcffa6e849023821b43cd5976d1bf65c9db652d4))

- **bindingsio**: Prioritize Cpanel::JSON::XS and accelerate outgoing serialization
  ([#654](https://github.com/fhempy/fhempy/pull/654),
  [`fcffa6e`](https://github.com/fhempy/fhempy/commit/fcffa6e849023821b43cd5976d1bf65c9db652d4))


## v0.1.787 (2026-10-15)

### Performance Improvements

- Optimize remove_special_charachters using str.translate
  ([#652](https://github.com/fhempy/fhempy/pull/652),
  [`c7c665a`](https://github.com/fhempy/fhempy/commit/c7c665a1768d09d5c0a43e450971c458e382909d))


## v0.1.786 (2026-10-15)

### Performance Improvements

- Reuse persistent thread pool in run_blocking ([#651](https://github.com/fhempy/fhempy/pull/651),
  [`eabf708`](https://github.com/fhempy/fhempy/commit/eabf708b8436867e195e111e5f3b11ed6673db77))


## v0.1.785 (2026-10-15)

### Bug Fixes

- **deps**: Bump aiohttp from 3.14.3 to 3.14.5 ([#650](https://github.com/fhempy/fhempy/pull/650),
  [`f08f349`](https://github.com/fhempy/fhempy/commit/f08f3497bff646519ea2b989a4333308dc70f7d2))

- **deps**: Bump async-upnp-client from 0.48.2 to 0.49.0
  ([#647](https://github.com/fhempy/fhempy/pull/647),
  [`8660833`](https://github.com/fhempy/fhempy/commit/86608332175615c978a2f93e1238db5738b49c1b))

- **deps**: Bump bleparser from 3.7.1 to 3.7.3 ([#649](https://github.com/fhempy/fhempy/pull/649),
  [`9a8d876`](https://github.com/fhempy/fhempy/commit/9a8d876b36ed1e7732b9b9a07801b6fdb69d4caa))

- **deps**: Bump pycryptodomex from 3.23.0 to 3.24.1
  ([#646](https://github.com/fhempy/fhempy/pull/646),
  [`739603a`](https://github.com/fhempy/fhempy/commit/739603afe3bc7d9846eff97ee93c21664cf85cd2))

- **deps**: Update manifest.json for async-upnp-client
  ([#647](https://github.com/fhempy/fhempy/pull/647),
  [`8660833`](https://github.com/fhempy/fhempy/commit/86608332175615c978a2f93e1238db5738b49c1b))

- **deps**: Update manifest.json for bleparser ([#649](https://github.com/fhempy/fhempy/pull/649),
  [`9a8d876`](https://github.com/fhempy/fhempy/commit/9a8d876b36ed1e7732b9b9a07801b6fdb69d4caa))

- **deps-dev**: Bump bleparser from 3.7.1 to 3.7.3
  ([#649](https://github.com/fhempy/fhempy/pull/649),
  [`9a8d876`](https://github.com/fhempy/fhempy/commit/9a8d876b36ed1e7732b9b9a07801b6fdb69d4caa))

- **deps-dev**: Bump vaillant-netatmo-api from 0.11.0 to 0.13.1
  ([#648](https://github.com/fhempy/fhempy/pull/648),
  [`a551985`](https://github.com/fhempy/fhempy/commit/a5519858b7c2efb2e20f7f3d472eebc95217d263))

- **erelax_vaillant**: Bump vaillant-netatmo-api to 0.13.1 and use homes API for set commands
  ([#648](https://github.com/fhempy/fhempy/pull/648),
  [`a551985`](https://github.com/fhempy/fhempy/commit/a5519858b7c2efb2e20f7f3d472eebc95217d263))

- **erelax_vaillant**: Use homes API for set commands (vaillant-netatmo-api 0.13)
  ([#648](https://github.com/fhempy/fhempy/pull/648),
  [`a551985`](https://github.com/fhempy/fhempy/commit/a5519858b7c2efb2e20f7f3d472eebc95217d263))

### Chores

- Relock after master merge ([#648](https://github.com/fhempy/fhempy/pull/648),
  [`a551985`](https://github.com/fhempy/fhempy/commit/a5519858b7c2efb2e20f7f3d472eebc95217d263))

- Relock after master merge ([#649](https://github.com/fhempy/fhempy/pull/649),
  [`9a8d876`](https://github.com/fhempy/fhempy/commit/9a8d876b36ed1e7732b9b9a07801b6fdb69d4caa))

- Relock after master merge ([#647](https://github.com/fhempy/fhempy/pull/647),
  [`8660833`](https://github.com/fhempy/fhempy/commit/86608332175615c978a2f93e1238db5738b49c1b))

- Relock after master merge ([#646](https://github.com/fhempy/fhempy/pull/646),
  [`739603a`](https://github.com/fhempy/fhempy/commit/739603afe3bc7d9846eff97ee93c21664cf85cd2))


## v0.1.784 (2026-10-14)

### Bug Fixes

- Pin semantic-release action to commit SHA ([#645](https://github.com/fhempy/fhempy/pull/645),
  [`f5decc0`](https://github.com/fhempy/fhempy/commit/f5decc0a16822c178e6e14566e8c56f90fa5c2e2))

- **deps**: Bump ai-edge-litert from 2.1.6 to 2.3.0
  ([#631](https://github.com/fhempy/fhempy/pull/631),
  [`69c669a`](https://github.com/fhempy/fhempy/commit/69c669aebc4129dc3fdf465d822f9cf0b9cbe562))

- **deps**: Bump bluetooth-auto-recovery from 1.4.2 to 1.6.4
  ([#607](https://github.com/fhempy/fhempy/pull/607),
  [`9df344b`](https://github.com/fhempy/fhempy/commit/9df344bf2e355607481b05b1f6c5b30819f08302))

- **deps**: Bump markdown2 from 2.4.13 to 2.5.5 ([#601](https://github.com/fhempy/fhempy/pull/601),
  [`083fa2d`](https://github.com/fhempy/fhempy/commit/083fa2dacbfb0943c25ceaee83e55861503e56b5))

- **deps**: Bump pygatt from 4.0.5 to 5.0.0 ([#606](https://github.com/fhempy/fhempy/pull/606),
  [`5b00dbe`](https://github.com/fhempy/fhempy/commit/5b00dbeb4eda240cf57a5bd1a5ec7523129210e6))

- **deps**: Bump websockets from 17.1 to 17.2 ([#630](https://github.com/fhempy/fhempy/pull/630),
  [`ed42eb2`](https://github.com/fhempy/fhempy/commit/ed42eb25a7c24bb688de3d8f2e39736fdef090f8))

### Features

- Release workflow on semantic-release 10 with selectable bump
  ([#645](https://github.com/fhempy/fhempy/pull/645),
  [`f5decc0`](https://github.com/fhempy/fhempy/commit/f5decc0a16822c178e6e14566e8c56f90fa5c2e2))


## v0.1.783 (2026-10-14)

### Bug Fixes

- Spotify command errors as reading, tuya Define with non-numeric energy
  ([#644](https://github.com/fhempy/fhempy/pull/644),
  [`a553c5d`](https://github.com/fhempy/fhempy/commit/a553c5dea5a7daea35d5edfb22bd9ba7a7e536a8))

Spotify commands report failures in the last_error reading and the set return text instead of
  tracebacks, and use default_device when no deviceid is given (#642). tuya, tuya_cloud and
  tuya_smartlife no longer fail Define on a non-numeric energy reading (#643).

Closes #642 Closes #643

- **arp_presence**: Validate targets and support MAC addresses
  ([#637](https://github.com/fhempy/fhempy/pull/637),
  [`ee35097`](https://github.com/fhempy/fhempy/commit/ee35097246df972df840ec3b8be737bb03a4cfa6))

ARP presence currently accepts malformed definitions and relies on external neighbour-table
  commands. This change validates targets in the module and uses Linux Netlink to read neighbour
  state directly.

- Accept one IPv4 address or a case-insensitive MAC address in colon, hyphen, Cisco dotted, or plain
  hexadecimal notation. - Keep validation and usage text in arp_presence; no module-specific rules
  are added to the Perl bridge. - Run bounded scans in the background, coalesce manual updates, and
  discard results belonging to an old definition. - Resolve MAC targets from the neighbour table,
  retain interface information for UDP probes, and count only REACHABLE/DELAY entries as present. -
  Reset presence/state consistently, log invalid definitions as errors, and omit empty task-stopping
  messages. - Document IP_OR_MAC, the accepted MAC formats, set update, and the interval attribute.

This is the cumulative ARP change through patch v0.04, including the README update. It is based
  directly on master at 8e78a0d7dc7041a7ed5b1e637107945ad828d64e and can be reviewed independently
  of the binding and help changes.

Local validation on Python 3.12: 45 ARP regression tests passed; one live Netlink test was skipped
  because this execution environment denies AF_NETLINK. The checks include real UDP loopback probes,
  parser/error cases, MAC normalization and resolution, scan ownership, cancellation, and readings.
  The harness also emitted two coroutine-not-awaited warnings when the existing generic task wrapper
  was cancelled before its first execution; this PR does not change that shared wrapper.

MAC mode needs an IPv4 mapping already present in the neighbour table; it does not sweep the subnet
  to discover an unknown MAC. A live FHEM/device test is still pending. The reported test results
  are local harness results, not GitHub Actions results.

- **help**: Render Markdown cleanly and reload README content
  ([#639](https://github.com/fhempy/fhempy/pull/639),
  [`d88697c`](https://github.com/fhempy/fhempy/commit/d88697c9efcfeb6b12e2bef8dba681556772714e))

The device help renderer inserts an extra HTML line break for every newline in the already-rendered
  Markdown, producing excessive spacing. Its process-wide and per-instance caches also keep README
  edits invisible until fhempy is restarted.

- Insert the Markdown renderer's HTML directly, without adding extra line breaks. - Enable fenced
  code blocks and serialize README HTML as JSON when embedding it in the page script. - Read and
  render the current README on each device-detail-page request, using the existing background
  helper.

After this code change is loaded, editing a module README only requires reloading the device detail
  page. Toggling the help section on a page that is already open does not fetch the file again. No
  file watcher or additional cache is introduced.

This is the cumulative help change through patch v0.02, based directly on master at
  8e78a0d7dc7041a7ed5b1e637107945ad828d64e. The arp_presence README content change is in its
  separate ARP branch.

Local validation on Python 3.12: four help-rendering tests passed, covering headings/code without
  added breaks, script-string escaping and intentional whitespace, edits visible to existing
  instances, and recovery when a README is created or removed. Python syntax and changed lines were
  checked. A live FHEMWEB rendering test remains pending; these are local harness results, not
  GitHub Actions results.

- **miio**: Log connection errors without traceback
  ([#641](https://github.com/fhempy/fhempy/pull/641),
  [`b7023a7`](https://github.com/fhempy/fhempy/commit/b7023a73cc7231a1312defcb3e8c721be2322b62))

Fixes #640


## v0.1.782 (2026-10-13)

### Bug Fixes

- **spotify**: Log connection errors once instead of a traceback every interval
  ([#636](https://github.com/fhempy/fhempy/pull/636),
  [`1590cd9`](https://github.com/fhempy/fhempy/commit/1590cd941f27e9c9880a29583bf38e87d0df1d47))

Fixes #635


## v0.1.781 (2026-10-13)

### Bug Fixes

- Clean up errors from fhempy log (geizhals, Smart Life, SSDP, zigbee2mqtt, miio, tuya)
  ([#634](https://github.com/fhempy/fhempy/pull/634),
  [`ea1fdb1`](https://github.com/fhempy/fhempy/commit/ea1fdb1e967f31934ea89f0e547352e28d3d977f))

- geizhals: no AttributeError when the product page can't be loaded or parsed; price readings still
  update, page errors logged once - tuya_smartlife: expired login (1010/sign invalid) sets state
  "login expired, please use set relogin" instead of an unhandled traceback; other errors retry with
  backoff - core/ssdp: pass the argument names async-upnp-client 0.48 expects; the advertisement
  listener and the SSDP search failed with TypeError, so DLNA devices were only found by chance.
  Listener retries on errors. - zigbee2mqtt: read PATH once from an interactive bash and run
  commands with a non-interactive bash, no more "cannot set terminal process group" / "no job
  control" lines in the log - miio: unreachable device logged once (and when it is back),
  python-miio "Got error when receiving" errors filtered - tuya: unreachable local device logged as
  one line without traceback, reconnect backoff up to 60s

Claude-Session: https://claude.ai/code/session_01WvAyfgr3cJwkBsxTFpKF5P

Co-authored-by: Claude <noreply@anthropic.com>


## v0.1.780 (2026-10-13)

### Bug Fixes

- **wienernetze_smartmeter**: Browser headers for log.wien login and login diagnostics
  ([#633](https://github.com/fhempy/fhempy/pull/633),
  [`671612a`](https://github.com/fhempy/fhempy/commit/671612a8a80ece90feb34597b7406fa86c488624))

- send browser like User-Agent/Accept headers in the log.wien login steps - error messages name the
  failing login step, the HTTP status and the message log.wien shows (e.g. invalid password,
  2FA/required action) - token errors include Keycloak's error_description - client logs each login
  step through the device logger (verbose 5), without query strings, codes or credentials

Claude-Session: https://claude.ai/code/session_01PSfi1tMioNAMzKV1Kzjtns

Co-authored-by: Claude <noreply@anthropic.com>


## v0.1.779 (2026-10-12)

### Bug Fixes

- **wienernetze_smartmeter**: Adapt login and API to Wiener Netze changes
  ([#632](https://github.com/fhempy/fhempy/pull/632),
  [`45f0af5`](https://github.com/fhempy/fhempy/commit/45f0af5c8d3a4eb799e5e9e5bf9ea681cce95133))

- log.wien login with PKCE (S256) and two-step username/password form - authorization code parsed
  from the Location fragment - API keys and URLs from app-config.json instead of scraping JS bundles
  - API errors raise instead of returning None, re-login once on 401, token expiry tracked - state
  reading: online / login failed / connection error / update failed

Claude-Session: https://claude.ai/code/session_01PSfi1tMioNAMzKV1Kzjtns

Co-authored-by: Claude <noreply@anthropic.com>


## v0.1.778 (2026-10-12)

### Bug Fixes

- **bluetooth**: Stop long discovery scans for unreachable pairing devices
  ([#629](https://github.com/fhempy/fhempy/pull/629),
  [`ed18992`](https://github.com/fhempy/fhempy/commit/ed18992ea29427957978a0a5dd23100c096c37a9))

A device that needs pairing but doesn't advertise was searched with three 60s classic+LE discovery
  scans every 5 minutes while holding the shared Bluetooth lock, so other BLE devices couldn't
  reconnect and the adapter (and the WiFi of Raspberry Pi combo chips) was busy ~40% of the time.

Pairing now does one LE-only 30s scan per attempt, reports connection 'not found' and backs off from
  5 minutes up to 1 hour.

Claude-Session: https://claude.ai/code/session_01ScyUix2gXmfq81iGG4Pbjq

Co-authored-by: Claude <noreply@anthropic.com>


## v0.1.777 (2026-10-12)

### Bug Fixes

- **homekit**: Wait for accessories that start after FHEM
  ([#628](https://github.com/fhempy/fhempy/pull/628),
  [`8f24467`](https://github.com/fhempy/fhempy/commit/8f24467bd6036ff826d36d114f834f1d18b673e7))

The gateway gave up after the first failed connection and stayed in error state, e.g. when
  Homebridge starts after FHEM. It now waits for aiohomekit's reconnect loop, which connects as soon
  as zeroconf announces the accessory. Unpaired gateways keep waiting for discovery. Accessory
  devices share the gateway connection.

Fixes #625


## v0.1.776 (2026-10-12)

### Bug Fixes

- **mqtt_ha_discovery**: Support full key names and skip non-config messages
  ([#627](https://github.com/fhempy/fhempy/pull/627),
  [`680dd22`](https://github.com/fhempy/fhempy/commit/680dd2267aec767d32b4520457cde82734bf0210))

Zigbee2MQTT and others send "device"/"state_topic" instead of the ESPHome abbreviations, which
  failed with KeyError 'dev' (#626). Discovery payloads are now normalized (abbreviations, ~ base
  topic), topics without node_id and device based discovery are supported, empty/invalid payloads
  are ignored.

readingList/setList used \$EVENT, which became a literal backslash since CommandAttr quotes with
  perlString; write $EVENT and repair existing entries. Light off command sent "on", brightness used
  a wrong JSON key.

Claude-Session: https://claude.ai/code/session_01RiP2L62jYcnhU9vguQqitC

Co-authored-by: Claude <noreply@anthropic.com>


## v0.1.775 (2026-10-10)

### Bug Fixes

- **tibber**: Clear message for invalid token and missing subscription
  ([#624](https://github.com/fhempy/fhempy/pull/624),
  [`50e2b0c`](https://github.com/fhempy/fhempy/commit/50e2b0c30dfd25b226aa6cb251be989573c7129d))

- invalid token: error log without traceback and state 'invalid token' - no home with an active
  subscription: warning and state, retried after the interval instead of IndexError - other
  connection errors at startup are retried after 60s - lock zipp 4.1.1 (CI install crashed when
  poetry downgraded zipp)

Refs #620


## v0.1.774 (2026-10-10)

### Bug Fixes

- **esphome**: Fixed MQTT client id for the Device Builder
  ([#623](https://github.com/fhempy/fhempy/pull/623),
  [`ad9fccf`](https://github.com/fhempy/fhempy/commit/ad9fccfed14a5386043d0797497bc6f2b65d7fd1))

esphome-device-builder connects to the MQTT broker of devices with mqtt: using
  esphome-dashboard-<random>, so FHEM's MQTT2_SERVER autocreated a new MQTT2_DEVICE on every
  dashboard start. Start it through a small launcher which fixes the client id to
  esphome-dashboard-fhempy-<NAME>.

Claude-Session: https://claude.ai/code/session_012RxFkmnErti7mPUZApeSnK

Co-authored-by: Claude <noreply@anthropic.com>


## v0.1.773 (2026-10-10)

### Bug Fixes

- **homekit**: Gateway state ready, no KeyError on pairing_data Attr
  ([#622](https://github.com/fhempy/fhempy/pull/622),
  [`d2333d6`](https://github.com/fhempy/fhempy/commit/d2333d63e4c302531ed267bd027e3ef9e608e2f2))

- set_attr_pairing_data used the Attr message hash, which has no HOMEKIT_ID internal (KeyError on
  every startup); it now uses the device hash and only re-runs the setup if the pairing data changed
  - the gateway sets state connecting/ready/error, it stayed at 'fhempy server offline' after a
  reconnect

Refs #620


## v0.1.772 (2026-10-10)

### Bug Fixes

- Homekit zeroconf handler, miio update_functions and xiaomi_tokens QR login
  ([#621](https://github.com/fhempy/fhempy/pull/621),
  [`9090047`](https://github.com/fhempy/fhempy/commit/9090047ea7c20e8600fa07d14e7084c1efa3825d))

- homekit: zeroconf calls service handlers with keyword arguments, the handler parameter 'zc' raised
  TypeError on every mDNS packet (endless log) - miio: update_functions (e.g. info:60) failed with
  'argument of type NoneType is not iterable' because send_command got params=None - xiaomi_tokens:
  QR login passed bound methods to run_blocking, which only accepts functools.partial

Fixes #620


## v0.1.771 (2026-10-10)

### Features

- **openmeteo_weather**: Replace google_weather with Open-Meteo weather module
  ([#619](https://github.com/fhempy/fhempy/pull/619),
  [`2295688`](https://github.com/fhempy/fhempy/commit/2295688c49b421fe9e33d47ec943658b8fefb881))

Google search only returns weather data to browsers running JavaScript, so google_weather got no
  data. The new module openmeteo_weather gets current weather and forecasts from Open-Meteo;
  locations (names, addresses, LAT,LON) are resolved via Nominatim with Open-Meteo geocoding as
  fallback. Readings are unchanged and google_weather stays as alias for existing devices.


## v0.1.770 (2026-10-10)

### Bug Fixes

- Issues after updating from 0.1.755, new xiaomi_tokens login
  ([#618](https://github.com/fhempy/fhempy/pull/618),
  [`61f5c48`](https://github.com/fhempy/fhempy/commit/61f5c48d36ed9d9702700c914cc6c3a85cdf1967))

- BindingsIo: no uninitialized warning for queued messages without NAME - tuya_cloud/tuya_smartlife:
  pin paho-mqtt 1.6.1 (tuya SDKs use the paho 1.x API) - tuya: report Tuya cloud errors in log and
  state instead of KeyError 'result' - miio: retry failed update functions after 30s, quieter logs -
  pkg_installer: name the module when its manifest.json is missing - xiaomi_tokens: replace micloud
  login with captcha, email code (2FA) and QR login

Fixes #613


## v0.1.769 (2026-10-09)

### Bug Fixes

- Quote all values in FHEM commands as single quoted perl strings
  ([#616](https://github.com/fhempy/fhempy/pull/616),
  [`a0e13e4`](https://github.com/fhempy/fhempy/commit/a0e13e4770c0498e0532f88768a52c90d26c5075))

Values in the perl commands sent to FHEM were inserted without escaping, partly into double quoted
  strings that perl interpolates. Values coming from the network, e.g. zeroconf announcements
  handled by discover_fhempy and discover_mdns, could therefore change the executed perl code. All
  values, device and reading names are now passed as escaped single quoted strings and the zeroconf
  discovery only accepts a valid ip address and port. getDeviceHashName had a perl syntax error and
  works again.

Claude-Session: https://claude.ai/code/session_01LxBGTkhdnEhpLRGGyG1j9w

Co-authored-by: Claude <noreply@anthropic.com>

- **homekit**: Restore zeroconf browser needed by aiohomekit, update aiohomekit to 4.0.1
  ([#617](https://github.com/fhempy/fhempy/pull/617),
  [`3473a5f`](https://github.com/fhempy/fhempy/commit/3473a5f54b1b3013199ec61122d5c344bd75c8a4))

#536 removed the AsyncServiceBrowser together with its unused handler. aiohomekit doesn't browse by
  itself, it attaches to an existing browser for _hap._tcp/_hap._udp, so Controller.async_start()
  raised TransportNotSupportedError and no HomeKit device worked. The browser is created again with
  a no-op handler; the controller is started only once. aiohomekit updated from 2.6.16 to 4.0.1.


## v0.1.768 (2026-10-08)

### Bug Fixes

- **eq3bt**: Validate weekprofile before sending it to the thermostat
  ([#615](https://github.com/fhempy/fhempy/pull/615),
  [`9557593`](https://github.com/fhempy/fhempy/commit/95575935303c8d222ce9637b7227b67927cb4c6d))

Invalid weekprofiles (mismatched time/temp lists, unordered times, not in 10 minute steps, not
  ending at 24:00, temps outside 4.5-30 in 0.5 steps) are returned as set error instead of failing
  in the background task.

### Features

- **eq3bt**: Set schedule via weekprofile ([#614](https://github.com/fhempy/fhempy/pull/614),
  [`e58515c`](https://github.com/fhempy/fhempy/commit/e58515c43af5370c1cfa4f55817a43d8020d2b1b))

Adds `set weekprofile` (JSON, compatible with 98_weekprofile) and shows 24:00 schedule ends
  correctly in schedule readings. Fixes a crash in bt_manager pairing when the event loop times out
  without an error.


## v0.1.767 (2026-10-07)

### Bug Fixes

- Define/undefine error handling in core and modules
  ([#611](https://github.com/fhempy/fhempy/pull/611),
  [`79c896f`](https://github.com/fhempy/fhempy/commit/79c896f7df4aaac29140162c6fe20798f7c3ef23))

* fix: Define/Undefine error handling in core and modules

Core: - attr disable 0 after disable 1 defines the device again (FHEM calls Attr before it stores
  the value, the old value was read) - attr disable 0 on a running device no longer calls Define
  twice - Undefine/Rename of a disabled device (never defined) doesn't crash - tasks of FhemModule
  are cancelled even if a module's Undefine fails - run_blocking doesn't block the event loop when
  its task is cancelled

Modules: Undefine closes connections/sessions/threads (discover_mdns,

gree_climate, homekit, mitemp2, nefit, nespresso_ble, object_detection, piclock,
  spotify_connect_player, volvo, wienerlinien, xiaomi_gateway3, meross devices), ssdp listeners are
  removed per device, discover_mdns no longer deadlocks the event loop, startup/login errors set a
  state and retry instead of ending the task (goodwe, huawei_modbus, erelax_vaillant, seatconnect,
  skodaconnect, warema, wienernetze_smartmeter, geizhals, mqtt_ha_discovery), wrong define arguments
  return the usage text, and tokens/keys are no longer logged (volvo, tuya, tuya_smartlife, ring,
  pyit600).

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_014q59aEHF9wFgwitb4eCG5j

* fix: don't log values from define args, MQTT or HTTP responses

* fix: geizhals alias as plain text, volvo error log without url

* fix: warema keeps the WMS http URL line, split long connect/login functions

---------

Co-authored-by: Claude <noreply@anthropic.com>


## v0.1.766 (2026-10-07)

### Bug Fixes

- Quiet fhempy restart and shutdown ([#610](https://github.com/fhempy/fhempy/pull/610),
  [`38822d6`](https://github.com/fhempy/fhempy/commit/38822d6a3032c4e7958e4374b46870388564c617))

- undefine_all skips devices without Define (disabled devices made the restart exit with code 2),
  logs failures per device as warning and cancels Undefine calls that don't finish within 60s -
  function calls arriving during restart/shutdown are answered without calling the module that is
  being undefined - replies on a closed connection are dropped instead of raising, so no
  ConnectionClosedError tracebacks and "FHEM stopped waiting" warnings after the server closes the
  connection - don't log define arguments (credentials) in error messages -
  tuya_cloud/tuya_smartlife: unregister of a device that never registered doesn't raise ValueError
  anymore - websocket close_timeout 2s, FHEM doesn't answer the close frame

Claude-Session: https://claude.ai/code/session_01FQSH7KYNTJjvVBaKfUC1yz

Co-authored-by: Claude <noreply@anthropic.com>

- **bindingsio**: Detect an unreachable fhempy peer via websocket keepalive
  ([#612](https://github.com/fhempy/fhempy/pull/612),
  [`bce7d78`](https://github.com/fhempy/fhempy/commit/bce7d78985f1b55044d614c08bf8db27a2fc10d2))

A peer that disappears without closing the TCP connection (power loss, unplugged cable) stayed
  'opened' forever, because neither side sent anything while idle. BindingsIo now pings fhempy every
  30s and disconnects (and reconnects via ReadyFn) when nothing was received for 90s. Empty frames
  such as pongs no longer stop frame processing.

Claude-Session: https://claude.ai/code/session_01Gd5wvpKp9Jd2MP7V7VTvRU

Co-authored-by: Claude <noreply@anthropic.com>

- **bindingsio**: Process queued fhempy commands without waiting for the next frame
  ([#605](https://github.com/fhempy/fhempy/pull/605),
  [`a319540`](https://github.com/fhempy/fhempy/commit/a319540747a5201b5db5e06341ce3a883a112174))

BindingsIo handles queued commands from fhempy for at most 300ms per read. Commands left over waited
  until the next websocket frame arrived, which in a quiet system can be the next ping, so fhempy
  logged 'FHEM took 10000ms for readingsBeginUpdate(...)'. The read path now schedules the same 0.1s
  follow-up timer as the function path, and only one such timer is pending at a time.

Claude-Session: https://claude.ai/code/session_01V6mG93UkpuHvAeABPQ6LFX

Co-authored-by: Claude <noreply@anthropic.com>


## v0.1.765 (2026-10-06)

### Bug Fixes

- Don't block other devices after FHEM stopped waiting for a function
  ([#595](https://github.com/fhempy/fhempy/pull/595),
  [`877590b`](https://github.com/fhempy/fhempy/commit/877590bbbb07b745bc5efabbdc74ecf2137992d4))

FHEM waits only 3s (30s on Define, 60s shortly after connect) for a function reply. fhempy kept the
  device in function_active until the Python function finished, so every command of all other
  devices was held back for up to fct_timeout.

BindingsIo now sends its timeout with each function call. fhempy releases the device when it expires
  (3s/30s if an older BindingsIo doesn't send it) and removes finished functions by id instead of
  popping the last one.

Claude-Session: https://claude.ai/code/session_01AVyHvXifx6id77ATPkeLbs

Co-authored-by: Claude <noreply@anthropic.com>

- Don't wait 180s for replies when the FHEM connection is closed
  ([#596](https://github.com/fhempy/fhempy/pull/596),
  [`94c7b1c`](https://github.com/fhempy/fhempy/commit/94c7b1ca8b3ba4a9b5f4b3289c398b635ac020b7))

* fix: don't wait 180s for replies when the FHEM connection is closed

send_and_wait only logged ConnectionClosed and then waited for the 180s timeout. Commands already
  waiting when FHEM closed the connection (e.g. FHEM restart) hung the same way, and so did commands
  sent while fhempy was stopping.

Commands now fail at once with ConnectionError on a closed connection and sendCommandName returns ""
  as on a timeout. When the websocket loop ends, all waiting commands are failed and function_active
  is cleared, since FHEM doesn't wait for any function anymore.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_01AVyHvXifx6id77ATPkeLbs

* fix: don't log the command text when the FHEM connection is closed

---------

Co-authored-by: Claude <noreply@anthropic.com>

- **esphome**: Start ESPHome Device Builder instead of removed dashboard
  ([#603](https://github.com/fhempy/fhempy/pull/603),
  [`13cd2e1`](https://github.com/fhempy/fhempy/commit/13cd2e134e15cbaf32b43f06dc6d5b3123072cf3))

* fix(esphome): start ESPHome Device Builder instead of removed dashboard

ESPHome 2026.9 removed the built-in "esphome dashboard" command. The esphome module now installs
  esphome-device-builder and runs it with fhempy's own Python, so it finds the esphome CLI in the
  same venv. The weblink also uses the configured port_dashboard.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_016vjnJPHSJifkARTF2Kb6br

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: Claude <noreply@anthropic.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **fhempyServer**: Show the Python of the venv after uv installed it
  ([#604](https://github.com/fhempy/fhempy/pull/604),
  [`a148c60`](https://github.com/fhempy/fhempy/commit/a148c6098c0da06f47d4f424518477ce0a5bf536))

The python reading was only updated before bin/fhempy created the venv, so it kept showing the
  system Python with the note that fhempy installs Python 3.13 via uv. It is now updated once the
  venv exists, and a Python installed by fhempy with uv is marked as such.

Claude-Session: https://claude.ai/code/session_01Rps5Xvf5hUayWjQPjyugKX

Co-authored-by: Claude <noreply@anthropic.com>

### Documentation

- Friendlier README with logo, quick start and module categories
  ([#598](https://github.com/fhempy/fhempy/pull/598),
  [`30673f5`](https://github.com/fhempy/fhempy/commit/30673f5fd010fa1ca69a8090ebf3cfe3cbab335e))

* docs: friendlier README with logo, quick start and module categories

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_016GWgfy5UEKN1iz2kzWSKvA

* docs: mention that fhempy installs Python 3.13 via uv on older systems

---------

Co-authored-by: Claude <noreply@anthropic.com>

### Performance Improvements

- Define devices with 4 instead of 9 roundtrips to FHEM
  ([#599](https://github.com/fhempy/fhempy/pull/599),
  [`ecfee1d`](https://github.com/fhempy/fhempy/commit/ecfee1dc9ff3b0daba38a9d837725e4808b25342))

Define asked FHEM for verbose, disable, $init_done, room, group, the attribute list and every module
  attribute one by one. fhem.getDeviceInfo now gets $init_done and any number of attribute values
  (optionally together with setDevAttrList) in one roundtrip, which brings a helloworld Define on
  restart from 9 to 4 sequential roundtrips.

The README is rendered when the detail page is opened (once per module type) instead of on every
  Define, and aiohttp and Cryptodome are imported when used, which cuts fhempy's import time by more
  than half.

Claude-Session: https://claude.ai/code/session_01A2Ea7GL4XaHUhrzGquwwad

Co-authored-by: Claude <noreply@anthropic.com>

- **bindingsio**: Warn when JSON::XS is missing ([#597](https://github.com/fhempy/fhempy/pull/597),
  [`d266699`](https://github.com/fhempy/fhempy/commit/d26669914296fcd1940cbd6cddf505f9e1536100))

Without libjson-xs-perl, JSON falls back to the pure Perl JSON::PP, which needs ~1ms to decode a
  20-reading fhempy message instead of ~4us. BindingsIo now shows the backend in the JSON_BACKEND
  internal and logs a hint on define if it's JSON::PP. The install instructions add libjson-xs-perl.

Claude-Session: https://claude.ai/code/session_01A2Ea7GL4XaHUhrzGquwwad

Co-authored-by: Claude <noreply@anthropic.com>


## v0.1.764 (2026-10-06)

### Bug Fixes

- Start fhempy from the FHEM directory when it is not $HOME
  ([#593](https://github.com/fhempy/fhempy/pull/593),
  [`6f7a1ea`](https://github.com/fhempy/fhempy/commit/6f7a1ea2d9089dc46f4cc4c6c10ec4f03317f97a))

Fixes #507

- **zigbee2mqtt**: Don't start a second instance on update
  ([#594](https://github.com/fhempy/fhempy/pull/594),
  [`716ce32`](https://github.com/fhempy/fhempy/commit/716ce3227bd2e515cde569f7461d9e65e7c17e96))

set update started the new zigbee2mqtt while the old one could still hold the serial port ("Cannot
  lock port"). The update now aborts if the old process doesn't stop, waits for the port to be
  released like restart does, and starts zigbee2mqtt again also when the update fails.

Claude-Session: https://claude.ai/code/session_013YiffuHqZrBUzvn6mkPMrf

Co-authored-by: Claude <noreply@anthropic.com>

### Chores

- **deps**: Bump actions/checkout from 5 to 7 ([#589](https://github.com/fhempy/fhempy/pull/589),
  [`4263dd2`](https://github.com/fhempy/fhempy/commit/4263dd25649b95485f2ff1f913d56bc5b3451f99))

Bumps [actions/checkout](https://github.com/actions/checkout) from 5 to 7. - [Release
  notes](https://github.com/actions/checkout/releases) -
  [Changelog](https://github.com/actions/checkout/blob/main/CHANGELOG.md) -
  [Commits](https://github.com/actions/checkout/compare/v5...v7)

--- updated-dependencies: - dependency-name: actions/checkout dependency-version: '7'

dependency-type: direct:production

update-type: version-update:semver-major

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump actions/setup-python from 6 to 7
  ([#592](https://github.com/fhempy/fhempy/pull/592),
  [`50a61c6`](https://github.com/fhempy/fhempy/commit/50a61c6f591bbc5fd98fb69e62d545f65e82273c))

Bumps [actions/setup-python](https://github.com/actions/setup-python) from 6 to 7. - [Release
  notes](https://github.com/actions/setup-python/releases) -
  [Commits](https://github.com/actions/setup-python/compare/v6...v7)

--- updated-dependencies: - dependency-name: actions/setup-python dependency-version: '7'

dependency-type: direct:production

update-type: version-update:semver-major

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump actions/stale from 10 to 11 ([#591](https://github.com/fhempy/fhempy/pull/591),
  [`364c901`](https://github.com/fhempy/fhempy/commit/364c901845405cb947fde07af3656308b829a007))

Bumps [actions/stale](https://github.com/actions/stale) from 10 to 11. - [Release
  notes](https://github.com/actions/stale/releases) -
  [Changelog](https://github.com/actions/stale/blob/main/CHANGELOG.md) -
  [Commits](https://github.com/actions/stale/compare/v10...v11)

--- updated-dependencies: - dependency-name: actions/stale dependency-version: '11'

dependency-type: direct:production

update-type: version-update:semver-major

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump EndBug/add-and-commit from 9 to 11
  ([#590](https://github.com/fhempy/fhempy/pull/590),
  [`b938dfb`](https://github.com/fhempy/fhempy/commit/b938dfbfaf4d6fa053298378c76a19c66a734033))

Bumps [EndBug/add-and-commit](https://github.com/endbug/add-and-commit) from 9 to 11. - [Release
  notes](https://github.com/endbug/add-and-commit/releases) -
  [Commits](https://github.com/endbug/add-and-commit/compare/v9...v11)

--- updated-dependencies: - dependency-name: EndBug/add-and-commit dependency-version: '11'

dependency-type: direct:production

update-type: version-update:semver-major

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump importlib-metadata from 7.1.0 to 7.2.1
  ([#587](https://github.com/fhempy/fhempy/pull/587),
  [`b385b2f`](https://github.com/fhempy/fhempy/commit/b385b2f648481f846d8c2be8b80eb53c9a6a5838))

* chore(deps-dev): bump six from 1.16.0 to 1.17.0

Bumps [six](https://github.com/benjaminp/six) from 1.16.0 to 1.17.0. -
  [Changelog](https://github.com/benjaminp/six/blob/main/CHANGES) -
  [Commits](https://github.com/benjaminp/six/compare/1.16.0...1.17.0)

--- updated-dependencies: - dependency-name: six dependency-version: 1.17.0

dependency-type: direct:development

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

* chore(deps): bump importlib-metadata from 7.1.0 to 7.2.1

Bumps [importlib-metadata](https://github.com/python/importlib_metadata) from 7.1.0 to 7.2.1. -
  [Release notes](https://github.com/python/importlib_metadata/releases) -
  [Changelog](https://github.com/python/importlib_metadata/blob/main/NEWS.rst) -
  [Commits](https://github.com/python/importlib_metadata/compare/v7.1.0...v7.2.1)

--- updated-dependencies: - dependency-name: importlib-metadata dependency-version: 7.2.1

dependency-type: direct:production

* chore(deps-dev): bump gitpython from 3.1.60 to 3.2.0

Bumps [gitpython](https://github.com/gitpython-developers/GitPython) from 3.1.60 to 3.2.0. -
  [Release notes](https://github.com/gitpython-developers/GitPython/releases) -
  [Changelog](https://github.com/gitpython-developers/GitPython/blob/main/CHANGES) -
  [Commits](https://github.com/gitpython-developers/GitPython/compare/3.1.60...3.2.0)

--- updated-dependencies: - dependency-name: gitpython dependency-version: 3.2.0

* chore: update zigbee2mqtt manifest for GitPython 3.2.0

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_01EcUDabxDKbPPAQhqsH3SFZ

* chore: relock poetry.lock and update manifests

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: Claude <noreply@anthropic.com>

- **deps**: Bump pycryptodomex from 3.20.0 to 3.23.0
  ([#585](https://github.com/fhempy/fhempy/pull/585),
  [`e2fedb9`](https://github.com/fhempy/fhempy/commit/e2fedb9a1136f72ef052b1e53134acc6caa60601))

* chore(deps): bump pycryptodomex from 3.20.0 to 3.23.0

Bumps [pycryptodomex](https://github.com/Legrandin/pycryptodome) from 3.20.0 to 3.23.0. - [Release
  notes](https://github.com/Legrandin/pycryptodome/releases) -
  [Changelog](https://github.com/Legrandin/pycryptodome/blob/master/Changelog.rst) -
  [Commits](https://github.com/Legrandin/pycryptodome/compare/v3.20.0...v3.23.0)

--- updated-dependencies: - dependency-name: pycryptodomex dependency-version: 3.23.0

dependency-type: direct:production

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

* chore(deps-dev): bump six from 1.16.0 to 1.17.0

Bumps [six](https://github.com/benjaminp/six) from 1.16.0 to 1.17.0. -
  [Changelog](https://github.com/benjaminp/six/blob/main/CHANGES) -
  [Commits](https://github.com/benjaminp/six/compare/1.16.0...1.17.0)

--- updated-dependencies: - dependency-name: six dependency-version: 1.17.0

dependency-type: direct:development

* chore(deps): bump importlib-metadata from 7.1.0 to 7.2.1

Bumps [importlib-metadata](https://github.com/python/importlib_metadata) from 7.1.0 to 7.2.1. -
  [Release notes](https://github.com/python/importlib_metadata/releases) -
  [Changelog](https://github.com/python/importlib_metadata/blob/main/NEWS.rst) -
  [Commits](https://github.com/python/importlib_metadata/compare/v7.1.0...v7.2.1)

--- updated-dependencies: - dependency-name: importlib-metadata dependency-version: 7.2.1

* chore(deps-dev): bump gitpython from 3.1.60 to 3.2.0

Bumps [gitpython](https://github.com/gitpython-developers/GitPython) from 3.1.60 to 3.2.0. -
  [Release notes](https://github.com/gitpython-developers/GitPython/releases) -
  [Changelog](https://github.com/gitpython-developers/GitPython/blob/main/CHANGES) -
  [Commits](https://github.com/gitpython-developers/GitPython/compare/3.1.60...3.2.0)

--- updated-dependencies: - dependency-name: gitpython dependency-version: 3.2.0

* chore: update zigbee2mqtt manifest for GitPython 3.2.0

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_01EcUDabxDKbPPAQhqsH3SFZ

* chore: relock poetry.lock and update manifests

* chore: keep pycryptodomex 3.23.0 after merge and relock

* chore: fix merge conflict in pyproject.toml and relock

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: Claude <noreply@anthropic.com>

- **deps-dev**: Bump gitpython from 3.1.60 to 3.2.0
  ([#588](https://github.com/fhempy/fhempy/pull/588),
  [`cc957e4`](https://github.com/fhempy/fhempy/commit/cc957e4858b44dff37503a2f6b1e87b7d77e1411))

* chore(deps-dev): bump gitpython from 3.1.60 to 3.2.0

Bumps [gitpython](https://github.com/gitpython-developers/GitPython) from 3.1.60 to 3.2.0. -
  [Release notes](https://github.com/gitpython-developers/GitPython/releases) -
  [Changelog](https://github.com/gitpython-developers/GitPython/blob/main/CHANGES) -
  [Commits](https://github.com/gitpython-developers/GitPython/compare/3.1.60...3.2.0)

--- updated-dependencies: - dependency-name: gitpython dependency-version: 3.2.0

dependency-type: direct:development

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

* chore: update zigbee2mqtt manifest for GitPython 3.2.0

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_01EcUDabxDKbPPAQhqsH3SFZ

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: Claude <noreply@anthropic.com>

- **deps-dev**: Bump six from 1.16.0 to 1.17.0 ([#586](https://github.com/fhempy/fhempy/pull/586),
  [`0fed6c3`](https://github.com/fhempy/fhempy/commit/0fed6c31bf65a1f16d082af65bdd219674acd44d))

* chore(deps-dev): bump six from 1.16.0 to 1.17.0

Bumps [six](https://github.com/benjaminp/six) from 1.16.0 to 1.17.0. -
  [Changelog](https://github.com/benjaminp/six/blob/main/CHANGES) -
  [Commits](https://github.com/benjaminp/six/compare/1.16.0...1.17.0)

--- updated-dependencies: - dependency-name: six dependency-version: 1.17.0

dependency-type: direct:development

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

* chore(deps-dev): bump gitpython from 3.1.60 to 3.2.0

Bumps [gitpython](https://github.com/gitpython-developers/GitPython) from 3.1.60 to 3.2.0. -
  [Release notes](https://github.com/gitpython-developers/GitPython/releases) -
  [Changelog](https://github.com/gitpython-developers/GitPython/blob/main/CHANGES) -
  [Commits](https://github.com/gitpython-developers/GitPython/compare/3.1.60...3.2.0)

--- updated-dependencies: - dependency-name: gitpython dependency-version: 3.2.0

* chore: update zigbee2mqtt manifest for GitPython 3.2.0

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_01EcUDabxDKbPPAQhqsH3SFZ

* chore: relock poetry.lock and update manifests

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: Claude <noreply@anthropic.com>

### Features

- Use uv for Python and package installation ([#602](https://github.com/fhempy/fhempy/pull/602),
  [`b898a25`](https://github.com/fhempy/fhempy/commit/b898a25d34389e5effe2bc76651cf1f30f3a08e0))

bin/fhempy installs uv and creates the fhempy venv with it. If the system Python is older than 3.13,
  uv installs Python 3.13. Venvs with Python < 3.12 or a broken interpreter are recreated. Packages
  are installed with uv pip install, pip stays as fallback. piwheels is only used if the venv Python
  matches the system Python.


## v0.1.763 (2026-10-03)

### Bug Fixes

- **eq3bt**: Handle offline thermostats and failed pairing without timeout spam
  ([#583](https://github.com/fhempy/fhempy/pull/583),
  [`b54e78f`](https://github.com/fhempy/fhempy/commit/b54e78fd050c153740b828ca398e1927c066010d))

* fix(bluetooth): keep retrying when eq3bt pairing or connection setup fails

A failed pairing attempt ended connect() without starting the connection loop, and nothing called
  connect() again, so every update and set command waited 30s for a connection that never came
  ("Timeout on update"). Pairing is now part of the connection loop and retried every 5 minutes,
  write/read restart the loop if it isn't running anymore, and the connection reading shows "pairing
  failed", "no adapter" or "not found" instead of staying silent.

gfprobt registered a coroutine object as connection listener, it now passes the method; connected is
  set before the listener runs so it can write to the device.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_01D2SffnEe6emHRemmbKDVdk

* fix(eq3bt): log an unreachable thermostat once instead of a timeout every update

---------

Co-authored-by: Claude <noreply@anthropic.com>

- **googlecast**: Catch RequestTimeout on wait during discovery
  ([#584](https://github.com/fhempy/fhempy/pull/584),
  [`3e81310`](https://github.com/fhempy/fhempy/commit/3e81310fe304d8a1ea33d2e9f138749edd66f4c5))

Due to a change of behavior in pychromecast v14+ (it will raise pychromecast.error.RequestTimeout
  when cast.wait(timeout) expires before the socket connection completes!), we have to wrap that
  wait into a try/except handler to avoid exceptions in the fhempy log.


## v0.1.762 (2026-10-03)

### Features

- **tuya**: Replace aiotinytuya with tinytuya Monitor
  ([#582](https://github.com/fhempy/fhempy/pull/582),
  [`006d606`](https://github.com/fhempy/fhempy/commit/006d606146bf59b2e7e115aa039edc4bb16835a8))

* feat(tuya): replace aiotinytuya with tinytuya Monitor

Local Tuya devices now keep one persistent connection that is watched by tinytuya's Monitor. Status
  changes pushed by the device update the readings immediately; the 5s updatedps and 60s status
  polling loops are gone. The Monitor sends heartbeats and reconnects automatically, and a full
  status is requested after every (re)connect.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_01CDfLogSQhvH3mFGBbvBLNm

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: Claude <noreply@anthropic.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>


## v0.1.761 (2026-10-03)

### Bug Fixes

- **alphaesscloud**: Update alphaessopenapi to 0.0.21
  ([#562](https://github.com/fhempy/fhempy/pull/562),
  [`e0f35b4`](https://github.com/fhempy/fhempy/commit/e0f35b4ca6e7296664bca7c9c0d3f9cc98e608d6))

0.0.21 keeps one aiohttp session per client instead of opening one per request, so the module now
  closes the client on Undefine and before reconnecting.

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **ble_monitor**: Update janus to 2.0.0 ([#578](https://github.com/fhempy/fhempy/pull/578),
  [`be69ecb`](https://github.com/fhempy/fhempy/commit/be69ecbdf45538dd1f679718220b6e1a28ff30ad))

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **deps**: Update aiofiles to 25.1.0 ([#581](https://github.com/fhempy/fhempy/pull/581),
  [`43c80c2`](https://github.com/fhempy/fhempy/commit/43c80c24e49c352c2d4f6fc3343f18d29d972948))

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **deps**: Update bleak to 3.0.2 together with esphome 2026.9.1
  ([#567](https://github.com/fhempy/fhempy/pull/567),
  [`4f42238`](https://github.com/fhempy/fhempy/commit/4f42238608fbf40c396f2966d4e22d90877b15d2))

* feat: require Python 3.12 or newer

Several maintained libraries (esphome, hyundai_kia_connect_api, huawei-solar, and through esphome
  pillow/cryptography security fixes) no longer support Python 3.11.

- pyproject: python >=3.12,<3.15, poetry.lock regenerated - CI matrix, tox envs and helper workflows
  moved to 3.12-3.14 - fhempyServer shows in the python reading that fhempy updates need Python
  3.12; it still starts on older versions so existing installs keep running the last compatible
  release

Installations on Python 3.11 (e.g. Debian 12 / Raspberry Pi OS Bookworm) stay on the last 3.11
  compatible version until Python is upgraded.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

* fix(deps): update bleak to 3.0.2 together with esphome 2026.9.1

esphome pins bleak, pillow, cryptography and zeroconf exactly, so they move together: - bleak 2.1.1
  -> 3.0.2 (BLE modules); the adapter is now passed via the bluez args, the adapter= keyword is
  deprecated in bleak 3 - esphome 2026.6.5 -> 2026.9.1 (needs Python 3.12) - pillow 12.2.0 -> 12.3.0
  and cryptography 48.0.1 -> 50.0.1 (CVE fixes) - zeroconf 0.150.0 -> 0.151.2 (core)

cryptography uses per-platform constraints in pyproject.toml because esphome keeps 48.0.1 on macOS
  x86_64; pyproject2manifest takes the first constraint for module manifests.

---------

Co-authored-by: Claude <noreply@anthropic.com>

- **deps**: Update bluetooth-adapters to 2.4.0 ([#575](https://github.com/fhempy/fhempy/pull/575),
  [`462017d`](https://github.com/fhempy/fhempy/commit/462017d7e906580099596133bc3664637f36cf97))

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **deps**: Update GitPython, pyjwt and setuptools for security fixes
  ([#558](https://github.com/fhempy/fhempy/pull/558),
  [`590bb0a`](https://github.com/fhempy/fhempy/commit/590bb0affe8e8831c49cf695dd74c54cb4ea0073))

- GitPython 3.1.43 -> 3.1.60 (zigbee2mqtt) - pyjwt 2.8.0 -> 2.15.1 (skodaconnect) - setuptools
  70.0.0 -> 84.0.0 (meross, miflora)

poetry.lock regenerated with Poetry 2.5.1.

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **deps**: Update websockets to 17.1 ([#577](https://github.com/fhempy/fhempy/pull/577),
  [`c4b5715`](https://github.com/fhempy/fhempy/commit/c4b57157194df39f54a057df29c8d965e6ed062b))

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **github_restore**: Apply restored zigbee2mqtt data after installation
  ([#557](https://github.com/fhempy/fhempy/pull/557),
  [`24ccfeb`](https://github.com/fhempy/fhempy/commit/24ccfeb06d7b6010064ce4ffa459576aaa3cce0c))

github_restore wrote zigbee2mqtt data directly to .fhempy/zigbee2mqtt. After the FHEM restart the
  zigbee2mqtt installation cloned into that directory and wrote a default configuration.yaml,
  overwriting the restored data. Restored zigbee2mqtt files are now staged in
  .fhempy/zigbee2mqtt_restore and zigbee2mqtt applies them after the installation, right before it
  starts, then removes the staging dir. A fresh clone is installed even if a restored fhem.save says
  the installation was successful.

Claude-Session: https://claude.ai/code/session_01SP2kJ4VoUgbC6i6E57FYYM

Co-authored-by: Claude <noreply@anthropic.com>

- **goodwe**: Update goodwe to 0.4.10 ([#563](https://github.com/fhempy/fhempy/pull/563),
  [`38a10ca`](https://github.com/fhempy/fhempy/commit/38a10ca51e1b95351a9669d9fe98d0ab71a4ad0c))

Bugfix release; the API used by the module (connect, read_runtime_data, get/set_operation_mode,
  sensors, OperationMode) is unchanged.

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **googlecast**: Replace unmaintained youtube_dl with yt-dlp
  ([#559](https://github.com/fhempy/fhempy/pull/559),
  [`3f055a1`](https://github.com/fhempy/fhempy/commit/3f055a159fa06748c9b8055b5ea2f0ebb30be5ad))

youtube_dl has had no release since 2021, carries an unfixed advisory (GHSA-22fp-mf44-f2mq) and no
  longer extracts current YouTube pages. yt-dlp is the maintained fork with the same YoutubeDL API.

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **googlecast**: Update pychromecast to 14.0.10 ([#560](https://github.com/fhempy/fhempy/pull/560),
  [`7442d21`](https://github.com/fhempy/fhempy/commit/7442d21c9a0a650e50f6fc03c58caa72c8875904))

pychromecast 14 changed a few APIs used by googlecast: - launch() callbacks now receive (msg_sent,
  response); the Spotify controller callback accepts them and skips sending when the launch failed -
  LaunchError was removed; the Spotify launch timeout raises RequestTimeout - media/receiver
  commands (play, pause, seek, volume, ...) now block until the device answers, so they run via
  utils.run_blocking instead of on the event loop

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **gree_climate**: Update greeclimate to 3.2.0 ([#576](https://github.com/fhempy/fhempy/pull/576),
  [`3741bfb`](https://github.com/fhempy/fhempy/commit/3741bfb1aff20acc4562b91e6418d14df4e7cd2a))

greeclimate 2+ answers state requests asynchronously, so readings are now updated from the
  DATA/RESULT handlers. Missing values no longer break the readings update, unused devices found
  during a scan are closed, and set mode now changes the mode instead of the power flag.

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **huawei_modbus**: Update huawei-solar to 3.0.7
  ([#571](https://github.com/fhempy/fhempy/pull/571),
  [`5a0f7be`](https://github.com/fhempy/fhempy/commit/5a0f7be19bc1a0deb802710b15568c2d40762e6a))

huawei-solar 3 removed HuaweiSolarBridge. The module now creates the device via
  create_tcp_client/create_device_instance and requests the same registers the old bridge update
  read, via batch_update.

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **kia_hyundai**: Update hyundai_kia_connect_api to 4.35.0
  ([#568](https://github.com/fhempy/fhempy/pull/568),
  [`1a21d42`](https://github.com/fhempy/fhempy/commit/1a21d42294f47b9db10dab81232a5109b59c4b43))

* feat: require Python 3.12 or newer

Several maintained libraries (esphome, hyundai_kia_connect_api, huawei-solar, and through esphome
  pillow/cryptography security fixes) no longer support Python 3.11.

- pyproject: python >=3.12,<3.15, poetry.lock regenerated - CI matrix, tox envs and helper workflows
  moved to 3.12-3.14 - fhempyServer shows in the python reading that fhempy updates need Python
  3.12; it still starts on older versions so existing installs keep running the last compatible
  release

Installations on Python 3.11 (e.g. Debian 12 / Raspberry Pi OS Bookworm) stay on the last 3.11
  compatible version until Python is upgraded.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

* fix(kia_hyundai): update hyundai_kia_connect_api to 4.35.0

4.23.0 was the last release supporting Python 3.11; 4.35.0 brings the current Hyundai/Kia cloud API
  fixes. The VehicleManager API used by the module is unchanged.

Also fixes set start_climate: VehicleManager.start_climate expects a ClimateRequestOptions object,
  the module passed the values as separate positional arguments, which raised a TypeError.

---------

Co-authored-by: Claude <noreply@anthropic.com>

- **mqtt_ha_discovery**: Replace asyncio_mqtt with aiomqtt 1.2.1
  ([#574](https://github.com/fhempy/fhempy/pull/574),
  [`9f11aab`](https://github.com/fhempy/fhempy/commit/9f11aab4e81c6b3e1b8d78639b1a472083ef28e9))

asyncio_mqtt was renamed to aiomqtt. aiomqtt 1.2.1 still uses paho-mqtt 1.x, which esphome pins to
  1.6.1, so all modules can share one environment. aiomqtt 2.x and paho-mqtt 2 need a newer esphome.
  Also drops the unused paho-mqtt and asyncio_mqtt requirements of xiaomi_gateway3 and
  xiaomi_gateway3_device and makes the broker reconnect actually loop.

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **object_detection**: Update opencv-python-headless to 5.0.0.93
  ([#580](https://github.com/fhempy/fhempy/pull/580),
  [`0ad58cb`](https://github.com/fhempy/fhempy/commit/0ad58cb9337f5fa456bbc3b5d514f10ac900abce))

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **prusalink**: Update pyprusalink to 3.1.0 ([#579](https://github.com/fhempy/fhempy/pull/579),
  [`7a6a031`](https://github.com/fhempy/fhempy/commit/7a6a03134892d1951fd83d7115be38070bc9aabb))

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **rct_power**: Update rctclient to 0.0.6 ([#564](https://github.com/fhempy/fhempy/pull/564),
  [`81b364a`](https://github.com/fhempy/fhempy/commit/81b364a0172e2e347a56c9dfaef4e513ec9ba48c))

The frame, registry and decode APIs used by the module are unchanged; 0.0.6 adds decoders for the
  battery cell objects, which were raw bytes before.

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **skodaconnect**: Update skodaconnect to 1.3.11
  ([#565](https://github.com/fhempy/fhempy/pull/565),
  [`6274c2b`](https://github.com/fhempy/fhempy/commit/6274c2bcc1079040dce013aba5ae204b6d601f9d))

Only metadata changed upstream (project URL, Python >= 3.11); no code change in the library.

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **tuya_smartlife**: Update tuya-device-sharing-sdk to 0.2.15
  ([#561](https://github.com/fhempy/fhempy/pull/561),
  [`26693fb`](https://github.com/fhempy/fhempy/commit/26693fb3de8de1545be1951e8145331c462cce70))

The SDK now calls SharingDeviceListener.update_device() with an extra dp_timestamps argument, so the
  listener accepts it; otherwise every status push from Tuya would raise a TypeError. 0.2.15 also
  rebuilds the MQTT connection with fresh credentials after disconnects.

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

- **zigbee2mqtt**: Replace unmaintained netifaces with ifaddr
  ([#573](https://github.com/fhempy/fhempy/pull/573),
  [`92e2e98`](https://github.com/fhempy/fhempy/commit/92e2e986b6e801ffbacd983fc394a6fb1afed811))

* fix(zigbee2mqtt): replace unmaintained netifaces with ifaddr

netifaces has had no release since 2021 and ships no wheels for current Python versions. ifaddr is
  already a core dependency.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

* fix(tests): don't fail child process test when the child is reaped during the /proc read

Reading /proc/<pid>/stat of a process that is reaped after open() raises ProcessLookupError (ESRCH),
  not FileNotFoundError.

---------

Co-authored-by: Claude <noreply@anthropic.com>

### Chores

- **deps**: Refresh poetry.lock and update test tooling
  ([#572](https://github.com/fhempy/fhempy/pull/572),
  [`d97328f`](https://github.com/fhempy/fhempy/commit/d97328fb5d2ace002f50ba1365f3c0c90371d83a))

Updates all transitive dependencies in poetry.lock to their latest compatible versions (idna,
  urllib3, h11, starlette and others with known advisories) and the dev tools tox 4.64.7, pytest
  9.1.1, pytest-asyncio 1.4.0, pytest-env 1.7.1, pytest-mock 3.16.0. tox needs packaging >= 26, so
  the core packaging pin moves to 26.3.

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>

### Features

- Require Python 3.12 or newer ([#566](https://github.com/fhempy/fhempy/pull/566),
  [`cbea887`](https://github.com/fhempy/fhempy/commit/cbea887f3ad5854844f53cf91b9d56d70cce6a56))

Several maintained libraries (esphome, hyundai_kia_connect_api, huawei-solar, and through esphome
  pillow/cryptography security fixes) no longer support Python 3.11.

- pyproject: python >=3.12,<3.15, poetry.lock regenerated - CI matrix, tox envs and helper workflows
  moved to 3.12-3.14 - fhempyServer shows in the python reading that fhempy updates need Python
  3.12; it still starts on older versions so existing installs keep running the last compatible
  release

Installations on Python 3.11 (e.g. Debian 12 / Raspberry Pi OS Bookworm) stay on the last 3.11
  compatible version until Python is upgraded.

Claude-Session: https://claude.ai/code/session_018qRqrbvESbh62u7Q9PesjR

Co-authored-by: Claude <noreply@anthropic.com>


## v0.1.760 (2026-10-03)

### Bug Fixes

- Show fhempy version after restart instead of "restart...please wait"
  ([#555](https://github.com/fhempy/fhempy/pull/555),
  [`e03f9f2`](https://github.com/fhempy/fhempy/commit/e03f9f24d41127118145a2edda568e02d752f5ca))

fhempy sends its version right after the websocket handshake. When that frame arrives together with
  the handshake response, FHEM's HttpUtils drops it and the version reading keeps "restart...please
  wait". BindingsIo now requests the version after connecting and fhempy answers the request.

Claude-Session: https://claude.ai/code/session_01D45LZg6WfZq8ipvGh2cSd9

Co-authored-by: Claude <noreply@anthropic.com>

### Features

- Recover stuck Bluetooth adapters automatically ([#556](https://github.com/fhempy/fhempy/pull/556),
  [`fe31fff`](https://github.com/fhempy/fhempy/commit/fe31fff623d208550e6967f6060ecf94ce12877b))

BLE modules using core/bluetoothle (blue_connect, eq3bt, gfprobt, mitemp2) now detect a stuck
  adapter (3 failed connects or scans without any advertisement) and recover it in escalating
  stages: D-Bus power cycle, bluetooth-auto-recovery reset (CAP_NET_ADMIN), sudo systemctl restart
  bluetooth (sudoers). A bluetoothd which doesn't answer on D-Bus is restarted right away. ble_reset
  passed "hci" instead of the adapter index to recover_adapter, so its reset never worked.

Claude-Session: https://claude.ai/code/session_01CyJVtoXgUpT1NpQNQdgfN4

Co-authored-by: Claude <noreply@anthropic.com>


## v0.1.759 (2026-10-03)

### Bug Fixes

- Ignore late FHEM replies instead of treating them as function calls
  ([#548](https://github.com/fhempy/fhempy/pull/548),
  [`a1c618d`](https://github.com/fhempy/fhempy/commit/a1c618d85687a9291f1f926b1265d4621fa00991))

When a command reply (awaitId) arrived while no listener was registered, for example after the
  command timed out, handle_message fell through to the function branch and failed with KeyError
  'id'.

Claude-Session: https://claude.ai/code/session_01LxBGTkhdnEhpLRGGyG1j9w

Co-authored-by: Claude <noreply@anthropic.com>

- Retry Define after a module failed to load ([#552](https://github.com/fhempy/fhempy/pull/552),
  [`9042daf`](https://github.com/fhempy/fhempy/commit/9042daff7e391d3afaad91761b98b452f6071049))

moduleLoadingRunning was only cleared after a successful load, so when installing dependencies or
  importing the module failed (e.g. network not ready at boot), every later Define of that device
  returned silently and the device stayed dead until fhempy was restarted.

Claude-Session: https://claude.ai/code/session_01LxBGTkhdnEhpLRGGyG1j9w

Co-authored-by: Claude <noreply@anthropic.com>

- Stop crashing on replies once a message waited longer than 60s
  ([#547](https://github.com/fhempy/fhempy/pull/547),
  [`ffd30f4`](https://github.com/fhempy/fhempy/commit/ffd30f419ffc73e7c24b80e47fd4f1f35e065515))

msg_handling_completed deleted stale entries from msg_received_time while iterating over it, so
  every reply raised "dictionary changed size during iteration" as soon as one message stayed
  unanswered for 60s. The resulting sendBackError then failed with a KeyError because the received
  timestamp was already removed.

Claude-Session: https://claude.ai/code/session_01LxBGTkhdnEhpLRGGyG1j9w

Co-authored-by: Claude <noreply@anthropic.com>

- Stop esphome and zigbee2mqtt processes reliably on fhempy update
  ([#553](https://github.com/fhempy/fhempy/pull/553),
  [`405fd59`](https://github.com/fhempy/fhempy/commit/405fd59b9f013700669b7cd407fe946cf9c76984))

The external processes kept running after a fhempy update or restart and blocked the new fhempy
  version: - stop_process checked `proc.poll is None` (the method, never None) - it talked to FHEM
  before stopping the process, so it never got to kill() when FHEM didn't answer during
  update/shutdown - processes started by the child (e.g. node behind bash) were not stopped -
  os._exit on restart left the child running

New core/child_process starts programs in their own process group and, on Linux, lets the kernel
  terminate them when fhempy exits. stop() signals the whole group and escalates to SIGKILL.

Claude-Session: https://claude.ai/code/session_01LxBGTkhdnEhpLRGGyG1j9w

Co-authored-by: Claude <noreply@anthropic.com>

- **deps**: Bump aiohttp to 3.14.3 and use Poetry 2.5.1 in CI
  ([#545](https://github.com/fhempy/fhempy/pull/545),
  [`1cd081d`](https://github.com/fhempy/fhempy/commit/1cd081d27c52bdf02fed0a6e45ac0bbb5d92d263))

Dependabot regenerates poetry.lock with Poetry 2.x, so CI now uses the same Poetry version and the
  lock file is regenerated with it. Replaces Dependabot PR #544.

Claude-Session: https://claude.ai/code/session_01VGKamXnHTzRoc1J8yNzaSS

Co-authored-by: Claude <noreply@anthropic.com>

- **deps**: Bump spotipy from 2.23.0 to 2.25.2 ([#543](https://github.com/fhempy/fhempy/pull/543),
  [`a2b5c4f`](https://github.com/fhempy/fhempy/commit/a2b5c4fe90e9cbd1050a701e9a2cbbbefecdbb8f))

Replaces the stale Dependabot PR #500, which conflicted with master. 2.25.x restricts permissions on
  the token cache file.

Claude-Session: https://claude.ai/code/session_01VGKamXnHTzRoc1J8yNzaSS

Co-authored-by: Claude <noreply@anthropic.com>

### Chores

- **deps**: Bump actions/stale from 9 to 10 ([#513](https://github.com/fhempy/fhempy/pull/513),
  [`257a32a`](https://github.com/fhempy/fhempy/commit/257a32ac93371c1c6756c580d69c60bacbaf6795))

* chore(deps): bump actions/stale from 9 to 10

Bumps [actions/stale](https://github.com/actions/stale) from 9 to 10. - [Release
  notes](https://github.com/actions/stale/releases) -
  [Changelog](https://github.com/actions/stale/blob/main/CHANGELOG.md) -
  [Commits](https://github.com/actions/stale/compare/v9...v10)

--- updated-dependencies: - dependency-name: actions/stale dependency-version: '10'

dependency-type: direct:production

update-type: version-update:semver-major

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **deps**: Bump shogo82148/actions-setup-perl from 1.33.0 to 1.35.0
  ([#511](https://github.com/fhempy/fhempy/pull/511),
  [`c95e877`](https://github.com/fhempy/fhempy/commit/c95e87725a54a563693929dbfca53843593c5b49))

* chore(deps): bump shogo82148/actions-setup-perl from 1.33.0 to 1.35.0

--- updated-dependencies: - dependency-name: shogo82148/actions-setup-perl dependency-version:
  1.35.0

dependency-type: direct:production

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

### Continuous Integration

- Fix red master (setup-perl attestation, child_process test race)
  ([#554](https://github.com/fhempy/fhempy/pull/554),
  [`ea2fd3c`](https://github.com/fhempy/fhempy/commit/ea2fd3c1db0d32cf5c4e6615211b15da5d5b61a6))

- actions-setup-perl 1.35.0 fails to verify the perl download attestation, so the FHEM module tests
  never ran since #511; go back to 1.33.0 - process_exists in test_child_process raced with the
  kernel reaping the stopped child between os.kill and reading /proc/<pid>/stat

Claude-Session: https://claude.ai/code/session_017XoP2it5p6F7D463oHG1Gg

Co-authored-by: Claude <noreply@anthropic.com>

### Performance Improvements

- Match FHEM replies to commands by awaitId lookup
  ([#551](https://github.com/fhempy/fhempy/pull/551),
  [`0036f63`](https://github.com/fhempy/fhempy/commit/0036f6341913a45af3a5f57ee7b291cf5659535c))

Replies from FHEM were matched by scanning a list of all waiting listeners and every reply was
  JSON-decoded twice. Listeners are now kept in a dict keyed by awaitId, receive the already decoded
  message and are removed when the command times out, so they no longer pile up. awaitIds come from
  a counter instead of random numbers, which could collide.

Claude-Session: https://claude.ai/code/session_01LxBGTkhdnEhpLRGGyG1j9w

Co-authored-by: Claude <noreply@anthropic.com>

- Send readings bulk updates to FHEM in one roundtrip
  ([#549](https://github.com/fhempy/fhempy/pull/549),
  [`4ecd563`](https://github.com/fhempy/fhempy/commit/4ecd563a082de6c8405228a61381a7f4c5c1b40e))

readingsBeginUpdate, every readingsBulkUpdate(IfChanged) and readingsEndUpdate were each a separate
  websocket roundtrip with its own perl eval in FHEM. The commands are now collected per device and
  sent together on readingsEndUpdate, like readingsSingleUpdateIfChanged already does. With 20
  readings an update goes from 22 roundtrips to 1 (5.2 ms -> 0.3 ms on loopback with an instantly
  answering FHEM).

readingsBulkUpdate(IfChanged) no longer returns FHEM's result, so fhem_forum and
  volvo_software_update now check for changes with ReadingsVal. Values are escaped for perl single
  quoted strings, including backslashes, so one value can't break the whole batch. readingsEndUpdate
  releases the device lock even if sending fails.

Claude-Session: https://claude.ai/code/session_01LxBGTkhdnEhpLRGGyG1j9w

Co-authored-by: Claude <noreply@anthropic.com>

- Wake waiting FHEM commands immediately instead of polling
  ([#550](https://github.com/fhempy/fhempy/pull/550),
  [`1612e37`](https://github.com/fhempy/fhempy/commit/1612e37ab3edd414a884aeae156cca9b97ecf574))

While FHEM waits for a function reply, fhempy holds back commands of other devices. They polled
  function_active every 100 ms, which added up to 100 ms latency per waiting command and woke every
  waiting coroutine 10 times a second. They now wait on a future that is resolved when
  function_active changes.

Claude-Session: https://claude.ai/code/session_01LxBGTkhdnEhpLRGGyG1j9w

Co-authored-by: Claude <noreply@anthropic.com>


## v0.1.758 (2026-10-02)

### Bug Fixes

- **miio**: Fix Define crash with click >= 8.2 ([#542](https://github.com/fhempy/fhempy/pull/542),
  [`c979825`](https://github.com/fhempy/fhempy/commit/c97982569d80e853d67c7f9909742ed6bfe84572))

python-miio 0.5.12 passes invoke_without_command positionally to click.MultiCommand; since click 8.2
  the second positional argument is 'commands', so DeviceGroup.commands becomes False. Read the
  commands from the DeviceGroupMeta registry (_device_group_commands) instead.

Claude-Session: https://claude.ai/code/session_01RgfCHxsjuGt1yntRFqb5aA

Co-authored-by: Claude <noreply@anthropic.com>

- **rct_power**: Read all default objects and keep updating after errors
  ([#541](https://github.com/fhempy/fhempy/pull/541),
  [`9c27761`](https://github.com/fhempy/fhempy/commit/9c277619d1fd8ff80c15218cc97b6416be607b95))

- two missing commas in DEFAULT_OBJECTS merged power_mng.battery_power_extern with power_mng.soc_max
  and power_mng.soc_strategy with battery.temperature, so these four objects were never read - the
  error path used the builtin hash instead of self.hash, which raised and skipped readingsEndUpdate
  after a connection error - re-enabling via attr disable 0 never restarted the update loop - log
  unknown object names from device_readings instead of ignoring them

Refs #518

Claude-Session: https://claude.ai/code/session_01VLo1dhjisDN5kx7gWTqq6J

Co-authored-by: Claude <noreply@anthropic.com>


## v0.1.757 (2026-10-02)

### Bug Fixes

- Propagate cancellation in sendCommandName ([#537](https://github.com/fhempy/fhempy/pull/537),
  [`fe01d12`](https://github.com/fhempy/fhempy/commit/fe01d120a46f8fd2caee03c586d138c0b09a1846))

sendCommandName no longer swallows asyncio.CancelledError and returns "", so callers see the
  cancellation. Error logging no longer concatenates str and Exception (which raised TypeError and,
  in send_and_wait, left the future unresolved until the 180s timeout) and logs tracebacks via
  logger.exception.

Fixes #527

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_01DPeuHmKf6rG9FhaSkss2P5

- Support Python 3.14 ([#534](https://github.com/fhempy/fhempy/pull/534),
  [`a10fd73`](https://github.com/fhempy/fhempy/commit/a10fd73e4b9ae756445207e7cb918b75cda05247))

* fix: support Python 3.14

- create the event loop explicitly in run(), asyncio.get_event_loop() no longer creates one in
  Python 3.14 ("There is no current event loop in thread 'MainThread'") - update aiohttp to 3.13.5,
  aiohttp 3.9.5 fails to import on Python 3.14 (typing.ByteString was removed) - update
  async-upnp-client to 0.48.2, 0.38.3 requires aiohttp<3.10 - regenerate poetry.lock

Closes #520

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_015fxf4QnqeMV6PfVn8M1BVG

* fix: drop async_timeout dependency and test on Python 3.14

aiohttp 3.13 no longer pulls in async-timeout on Python >= 3.11, so wienernetze_smartmeter and
  pyit600 failed to import in CI.

- rct_power, wienernetze_smartmeter: use asyncio.timeout (Python 3.11+) - pyit600: add async-timeout
  to the manifest, pyit600 0.5.1 imports it without declaring it - tox/CI: test on Python 3.11-3.14
  (tox envs were still py38-py311)

Claude-Session: https://claude.ai/code/session_01R9jxufMHwSUDXmCTCJEovv

* test(tibber): wait up to 30s for realtime data instead of a fixed 10s

The demo api sometimes needs longer than 10s to deliver the first realtime measurement, which made
  the 3.13 job fail with KeyError rt_currentL3 while the other Python versions passed.

* test(tibber): accept both demo homes

The tibber demo account has two homes ('Winterfell Castle 1' and '123 Main St') and the api returns
  them in varying order, so the module picks either one as first home. Accept both addresses and
  only require realtime readings when the home supports realtime consumption.

* test(tibber): reset leaked readings and wait for the home update

mock_fhem.readings is shared between tests and the ring test also uses 'testdevice', so its
  'address' reading made the wait loop stop before tibber had written its home readings. Clear the
  device readings first, wait for 'home_id' and allow for one 60s retry of the home update.

---------

Co-authored-by: Claude <noreply@anthropic.com>

- **fhempyServer**: Don't crash FHEM when python version can't be parsed
  ([#538](https://github.com/fhempy/fhempy/pull/538),
  [`8ae6417`](https://github.com/fhempy/fhempy/commit/8ae6417e651c7bf0b8aabd15fce981f5d0c5b4d4))

version->declare died on output like "Python 3.14.3" when sed is not available (Windows) or on empty
  output, which took down FHEM. Parse the version in Perl, catch errors and report a reading
  instead.

Claude-Session: https://claude.ai/code/session_01KrLUuFHoihvHcsrEnSTSik

Co-authored-by: Claude <noreply@anthropic.com>

- **xiaomi_gateway3**: Let cancellation propagate in get_room_mapping
  ([#539](https://github.com/fhempy/fhempy/pull/539),
  [`32b9400`](https://github.com/fhempy/fhempy/commit/32b9400b926f7e45f31af2da0706621a8a952f4b))

* fix(xiaomi_gateway3): let cancellation propagate in get_room_mapping

Bare except clauses in get_room_mapping and update_zigbee_firmware also caught
  asyncio.CancelledError, so a cancelled task returned the "Can't get from cloud" error string
  instead of being cancelled. Catch Exception instead and add regression tests.

Fixes #529

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_017WFE459qRjppa6QtmyYW3i

* test(xiaomi_gateway3): install module dependencies before import

The mocked test env only has core deps; install the module's manifest requirements first, like the
  other module tests do.

---------

Co-authored-by: Claude <noreply@anthropic.com>

- **xiaomi_gateway3**: Let task cancellation propagate in AsyncMiIO
  ([#535](https://github.com/fhempy/fhempy/pull/535),
  [`ebcec93`](https://github.com/fhempy/fhempy/commit/ebcec934ff3d7c7d34e22957c1cd74af6a00f3e5))

Bare except clauses in AsyncMiIO.ping, send and send_bulk caught asyncio.CancelledError, so a
  cancelled ping returned False and a cancelled send kept retrying. Catch Exception instead.

Fixes #528

Claude-Session: https://claude.ai/code/session_015aeaHyUoaANR4Fad8XZrgg

Co-authored-by: Claude <noreply@anthropic.com>

- **zappi**: Detect zappi serial behind external hub
  ([#540](https://github.com/fhempy/fhempy/pull/540),
  [`2342ae2`](https://github.com/fhempy/fhempy/commit/2342ae2d5bf74a6781094f42d01a07407c9556b8))

The API key belongs to the myenergi hub, so the serial given at define is the hub serial. For a
  zappi v1 with external hub this differs from the zappi serial, and /cgi-jstatus-Z<hub serial> has
  no "zappi" key, which raised KeyError: 'zappi'. Look the zappi up via /cgi-jstatus-* instead and
  set a state reading when none is found or the request fails.

Claude-Session: https://claude.ai/code/session_01FESmgaezJpinm5sLWcnLao

Co-authored-by: Claude <noreply@anthropic.com>

### Features

- **kia_hyundai**: Add force_update set command ([#533](https://github.com/fhempy/fhempy/pull/533),
  [`add5152`](https://github.com/fhempy/fhempy/commit/add5152364e2b8da9617d0e28a572c2890458d1b))

* fix: repair failing tests after dependency update

- core: migrate websocket server to websockets>=14 asyncio API and bump websockets to 15.0.1
  (pyTibber/gql 4 requires websockets>=14.2) - bluetoothle: import BluetoothManager lazily so that
  modules without pairing (gfprobt, mitemp2, blue_connect) do not require dbus/PyGObject;
  PairingState moved to core/bt_pairing_state.py - object_detection: opencv-python-headless
  4.14.0.94 (numpy 2 support), replace tflite-runtime with ai-edge-litert 2.1.6 (wheels for py3.11+)
  - skodaconnect, wienernetze_smartmeter: lxml 6.1.3 (wheels for py3.13) - spotify_connect_player:
  playwright 1.63.0 (py3.13 support) - alphaess: rename module directory to alphaesscloud to match
  its module name and documented define syntax - CI: install cairo and gobject-introspection headers
  for PyGObject - regenerate poetry.lock

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_015fxf4QnqeMV6PfVn8M1BVG

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

* fix(kia_hyundai): update hyundai_kia_connect_api to 4.23.0

pyproject.toml still pinned 3.19.1, so the manifest auto-update action reverted the manifest from
  4.21.0 to 3.19.1. 4.23.0 is the latest release supporting Python 3.11. It requires
  beautifulsoup4>=4.15.0, therefore beautifulsoup4 is updated to 4.15.0 for all modules.

* test(tibber): use current Tibber demo token

The demo token shipped with pyTibber 0.29.0 is no longer accepted by the Tibber API (no viewer name,
  no homes). Use the demo token from pyTibber 0.38.0 instead.

* fix(tibber): update pyTibber to 0.38.0

pyTibber 0.29.0 is incompatible with gql 4 (realtime subscription fails with
  "'TibberWebsocketsTransport' object has no attribute 'websocket'") and ships a demo token that is
  no longer valid.

- port the module to the pyTibber 0.38 API: update_price_info(), current_price_info and _price_info
  were removed, prices are read from update_info() / price_total / info - Tibber provides
  quarter-hourly prices now, hourly readings (today_HH00, cheapest/highest hour and windows) use
  hourly averages - current_price_* readings are updated every quarter hour - test: use DEMO_TOKEN
  from pyTibber again, the demo address changed - add pyTibber to the "all" dependency group and
  regenerate poetry.lock

* test(tibber): restore expected demo address

With pyTibber 0.38 the demo account returns 'Winterfell Castle 1' again, '123 Main St' was only
  returned by pyTibber 0.29.

* feat(kia_hyundai): add force_update set command

set <device> force_update requests the current state directly from the car
  (VehicleManager.force_refresh_vehicle_state) and updates the readings afterwards. update_data and
  the periodic update keep using the cached cloud state, as a forced refresh wakes up the car and
  may be rate limited.

Closes #530

---------

Co-authored-by: Claude <noreply@anthropic.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>


## v0.1.756 (2026-10-02)

### Bug Fixes

- Repair failing tests after dependency update ([#532](https://github.com/fhempy/fhempy/pull/532),
  [`64e1c39`](https://github.com/fhempy/fhempy/commit/64e1c3960667066958bfce11f23290900a957d9e))

- core: migrate websocket server to websockets>=14 asyncio API, websockets 15.0.1 - bluetoothle:
  import BluetoothManager lazily, dbus/PyGObject only needed for pairing - tibber: update to
  pyTibber 0.38.0, hourly readings use averages of quarter-hourly prices - object_detection:
  opencv-python-headless 4.14.0.94, ai-edge-litert instead of tflite-runtime - lxml 6.1.3,
  playwright 1.63.0, hyundai_kia_connect_api 4.23.0, beautifulsoup4 4.15.0 - alphaess: rename module
  directory to alphaesscloud - CI: install cairo and gobject-introspection headers for PyGObject

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

Claude-Session: https://claude.ai/code/session_015fxf4QnqeMV6PfVn8M1BVG

### Chores

- Update GitHub Actions workflows to use Ubuntu 24.04 and latest action versions
  ([`4f068ed`](https://github.com/fhempy/fhempy/commit/4f068edbdc1cb91890e3a0075eff7fa5d348a1f4))

### Features

- **fhempy**: Add CommandList
  ([`1cf1d26`](https://github.com/fhempy/fhempy/commit/1cf1d2651fadf53cdd7391873ba410337ebb1f79))


## v0.1.755 (2026-10-01)


## v0.1.754 (2025-10-11)

### Bug Fixes

- **zigbee2mqtt**: Fix venv usage
  ([`5fc5e45`](https://github.com/fhempy/fhempy/commit/5fc5e45136329c895a61f7229ddb08d43c61dfee))

### Chores

- **deps**: Bump shogo82148/actions-setup-perl from 1.31.4 to 1.33.0
  ([#489](https://github.com/fhempy/fhempy/pull/489),
  [`2879095`](https://github.com/fhempy/fhempy/commit/2879095a388e97b021aa35b7c7aa1fed7bb8d694))

- **deps-dev**: Bump virtualenv from 20.25.1 to 20.26.6
  ([#483](https://github.com/fhempy/fhempy/pull/483),
  [`060fd43`](https://github.com/fhempy/fhempy/commit/060fd4310574e1f1250ec0e505c086faab79e93a))


## v0.1.753 (2025-03-09)

### Bug Fixes

- **piclock**: Update pillow library ([#502](https://github.com/fhempy/fhempy/pull/502),
  [`1ca056b`](https://github.com/fhempy/fhempy/commit/1ca056bd26ee733144335d717c85da0dc686b039))


## v0.1.752 (2025-03-02)

### Bug Fixes

- **tuya_smartlife**: Fix signature of update_device callback
  ([#501](https://github.com/fhempy/fhempy/pull/501),
  [`0b4a321`](https://github.com/fhempy/fhempy/commit/0b4a32122faada57795ed636e25547715cb9e3c7))

Co-authored-by: Qowy <marco.drummer@outlook.com>


## v0.1.751 (2025-02-27)

### Bug Fixes

- **meross**: Update manifest.json ([#496](https://github.com/fhempy/fhempy/pull/496),
  [`0e270e2`](https://github.com/fhempy/fhempy/commit/0e270e25b713de08669983845bf881129d8ea6f9))

Getting mfaLockExpired due to a meross API change. Updating to 0.4.8.0 fixed it.

- **tuya_smartlife**: Fix for issue 498 ([#499](https://github.com/fhempy/fhempy/pull/499),
  [`67ef9e4`](https://github.com/fhempy/fhempy/commit/67ef9e4664d8f075cb227d4856557f3126151614))


## v0.1.750 (2025-02-10)

### Features

- **zigbee2mqtt**: Support 2.x.x version
  ([`15c7906`](https://github.com/fhempy/fhempy/commit/15c790646ee1e520ca7dd702a58659b5709699a0))


## v0.1.749 (2025-01-26)

### Bug Fixes

- **fusionsolar**: Fix fusionsolar API ([#487](https://github.com/fhempy/fhempy/pull/487),
  [`15e6d48`](https://github.com/fhempy/fhempy/commit/15e6d48138de1830723a738886372463b3a5dae0))


## v0.1.748 (2025-01-24)

### Bug Fixes

- **ddnssde**: Fix csrf token
  ([`8dcc773`](https://github.com/fhempy/fhempy/commit/8dcc7736066554dd34b44141c135cc546efce9ad))


## v0.1.747 (2025-01-24)

### Bug Fixes

- **ddnssde**: Fix indent
  ([`b4864c6`](https://github.com/fhempy/fhempy/commit/b4864c6d22aaedbbef421e580893a81c19e4d1f1))


## v0.1.746 (2025-01-24)

### Bug Fixes

- **ddnssde**: Add csrf_token support
  ([`354bf6a`](https://github.com/fhempy/fhempy/commit/354bf6a87333b5577ad418fe1f282e4700292566))


## v0.1.745 (2024-12-29)

### Bug Fixes

- **tuya_smartlife**: Update lib to 0.2.1
  ([`be6f26f`](https://github.com/fhempy/fhempy/commit/be6f26fd790abc57aeee83985a01356c68cc5772))


## v0.1.744 (2024-12-29)

### Chores

- **deps**: Bump python-semantic-release/python-semantic-release
  ([#477](https://github.com/fhempy/fhempy/pull/477),
  [`3c09521`](https://github.com/fhempy/fhempy/commit/3c095214cae72b582565d0c3b7c90a02dd48c14d))

- **deps**: Bump shogo82148/actions-setup-perl from 1.31.3 to 1.31.4
  ([#467](https://github.com/fhempy/fhempy/pull/467),
  [`3eeceb2`](https://github.com/fhempy/fhempy/commit/3eeceb205935649fda212f2e4a188fe94a7a06c8))

- **deps-dev**: Bump pytest-asyncio from 0.23.6 to 0.25.0
  ([#472](https://github.com/fhempy/fhempy/pull/472),
  [`df02781`](https://github.com/fhempy/fhempy/commit/df02781664afbd18d217a3a26580d4ccb7a0da34))

### Features

- **esphome**: Update to 2024.12.2
  ([`e8cf875`](https://github.com/fhempy/fhempy/commit/e8cf87594ab39e88336de20af84182d84a2a1f63))

- **esphome**: Update to 2024.12.2
  ([`fbdcef1`](https://github.com/fhempy/fhempy/commit/fbdcef10a2a5676d3a12fd0a50d1432038f05e5b))


## v0.1.743 (2024-11-12)

### Bug Fixes

- **huawei_modbus**: Add 60s sleep before reconnect
  ([`1890639`](https://github.com/fhempy/fhempy/commit/18906394cfc8f38487f0b1b6d6383baa26a11df9))

- **tuya_smartlife**: Fix for TypeError: 'DeviceFunction' object is not subscriptable'
  ([#465](https://github.com/fhempy/fhempy/pull/465),
  [`65c5fae`](https://github.com/fhempy/fhempy/commit/65c5faebae40c329f2b6723d9f6beaac2c54acc5))

- **zigbee2mqtt**: Fix nodejs installations with nvm
  ([`4c1858a`](https://github.com/fhempy/fhempy/commit/4c1858aee136cda810274609059d12d1f78f2e3f))

- **zigbee2mqtt**: Revert last commits
  ([`38e3558`](https://github.com/fhempy/fhempy/commit/38e35584c21a71eef9791b0770c16a48b1ec29ce))

- **zigbee2mqtt**: Support nvm installations
  ([`2f3d17a`](https://github.com/fhempy/fhempy/commit/2f3d17a5eac0d8500942a3c68a1cf536d29e16a8))

### Chores

- **deps**: Bump certifi from 2024.2.2 to 2024.7.4
  ([#438](https://github.com/fhempy/fhempy/pull/438),
  [`c34bdb6`](https://github.com/fhempy/fhempy/commit/c34bdb6dd268a7e355692bb9600952bd283bc3c7))

- **deps**: Bump python-semantic-release/python-semantic-release
  ([#444](https://github.com/fhempy/fhempy/pull/444),
  [`c953566`](https://github.com/fhempy/fhempy/commit/c95356630e2a448a2c72e89ba42bf708f042999a))

- **deps**: Bump python-semantic-release/python-semantic-release
  ([#462](https://github.com/fhempy/fhempy/pull/462),
  [`f30049d`](https://github.com/fhempy/fhempy/commit/f30049dabfd590e5bc2dbca5a72a91a0b6489e2c))

Bumps
  [python-semantic-release/python-semantic-release](https://github.com/python-semantic-release/python-semantic-release)
  from 9.8.5 to 9.12.0. - [Release
  notes](https://github.com/python-semantic-release/python-semantic-release/releases) -
  [Changelog](https://github.com/python-semantic-release/python-semantic-release/blob/master/CHANGELOG.md)
  -
  [Commits](https://github.com/python-semantic-release/python-semantic-release/compare/v9.8.5...v9.12.0)

--- updated-dependencies: - dependency-name: python-semantic-release/python-semantic-release
  dependency-type: direct:production

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump requests from 2.31.0 to 2.32.2 ([#443](https://github.com/fhempy/fhempy/pull/443),
  [`fd1c86e`](https://github.com/fhempy/fhempy/commit/fd1c86eaa39e77dac92d04c8ca2f1a870b9632c6))

- **deps**: Bump shogo82148/actions-setup-perl from 1.29.0 to 1.30.0
  ([#436](https://github.com/fhempy/fhempy/pull/436),
  [`a990dd2`](https://github.com/fhempy/fhempy/commit/a990dd2ea5d16cb038cb4f94f6d7c4f63699474a))

- **deps**: Bump shogo82148/actions-setup-perl from 1.30.0 to 1.31.3
  ([#457](https://github.com/fhempy/fhempy/pull/457),
  [`d4d078c`](https://github.com/fhempy/fhempy/commit/d4d078cb35f0dcebfecac236a8050bc591353a32))

- **deps**: Bump urllib3 from 2.2.1 to 2.2.2 ([#437](https://github.com/fhempy/fhempy/pull/437),
  [`9195575`](https://github.com/fhempy/fhempy/commit/9195575e8f957efae1d5948682cbf5cd12ae121d))

- **deps**: Bump zipp from 3.18.1 to 3.19.1 ([#440](https://github.com/fhempy/fhempy/pull/440),
  [`ec35a43`](https://github.com/fhempy/fhempy/commit/ec35a43044b39f797a575d1792dc22190dc776ba))

- **deps-dev**: Bump btsocket from 0.2.0 to 0.3.0
  ([#447](https://github.com/fhempy/fhempy/pull/447),
  [`e8eeab2`](https://github.com/fhempy/fhempy/commit/e8eeab2b5cc6661d8f0f0a4ce88f9e9e5febfb62))

- **deps-dev**: Bump goodwe from 0.4.0 to 0.4.8 ([#450](https://github.com/fhempy/fhempy/pull/450),
  [`238b382`](https://github.com/fhempy/fhempy/commit/238b382543267e4d80881e183f86a8e106df92be))

- **deps-dev**: Bump pytest from 8.1.1 to 8.2.2 ([#442](https://github.com/fhempy/fhempy/pull/442),
  [`43c9f27`](https://github.com/fhempy/fhempy/commit/43c9f27fd8ca4372aaaef4de8664c9ed65ab28e7))

- **deps-dev**: Bump setuptools from 69.5.1 to 70.0.0
  ([#441](https://github.com/fhempy/fhempy/pull/441),
  [`b64f2d0`](https://github.com/fhempy/fhempy/commit/b64f2d0377d00f0d13b208279d246b553d77650c))

- **deps-dev**: Bump tox from 4.14.2 to 4.15.1 ([#435](https://github.com/fhempy/fhempy/pull/435),
  [`25dccd1`](https://github.com/fhempy/fhempy/commit/25dccd1dd017428be357f76e332732186d151146))

- **deps-dev**: Bump tqdm from 4.66.2 to 4.66.3 ([#420](https://github.com/fhempy/fhempy/pull/420),
  [`1031c0c`](https://github.com/fhempy/fhempy/commit/1031c0c714bc974b0feffe8077218ce041e6cd4c))

### Features

- **pyit600**: Reading for current_humidity added
  ([#458](https://github.com/fhempy/fhempy/pull/458),
  [`ae91811`](https://github.com/fhempy/fhempy/commit/ae918117784d995c4cd46b131746545cb898a910))

* Add reading current humidity

* Update README.md

Add SQ610RF to supported devices


## v0.1.742 (2024-05-09)

### Bug Fixes

- **ring**: Update ring_doorbell to 0.8.11 ([#428](https://github.com/fhempy/fhempy/pull/428),
  [`394910c`](https://github.com/fhempy/fhempy/commit/394910ca7d9cb3acc3b46f4b5b48f9bac75dd798))

Update ring_doorbell to 0.8.11

### Chores

- **deps-dev**: Bump esphome from 2024.3.2 to 2024.4.2
  ([#418](https://github.com/fhempy/fhempy/pull/418),
  [`666d2d3`](https://github.com/fhempy/fhempy/commit/666d2d3eba41643a8ea6f459e4c5f23bd30fc815))

- **deps-dev**: Bump goodwe from 0.3.1 to 0.4.0 ([#424](https://github.com/fhempy/fhempy/pull/424),
  [`1c390bb`](https://github.com/fhempy/fhempy/commit/1c390bb3c58650fc0bb2ace79ab30e4d0c993c4f))


## v0.1.741 (2024-05-04)

### Bug Fixes

- **volvo**: Fixing broken Volvo integration ([#422](https://github.com/fhempy/fhempy/pull/422),
  [`4336a52`](https://github.com/fhempy/fhempy/commit/4336a52cc560835f36a3b9f082399f13bd9909a6))

* bugfix: added support for Volvo API v2

feat: adding more car information

* fix: fixing commands invocation for volvo API v2

### Chores

- **deps**: Bump python-semantic-release/python-semantic-release
  ([#416](https://github.com/fhempy/fhempy/pull/416),
  [`f2ff9d3`](https://github.com/fhempy/fhempy/commit/f2ff9d37c3adfc1943fc73b86be068a116187019))

- **deps-dev**: Bump bluetooth-auto-recovery from 1.4.0 to 1.4.1
  ([#410](https://github.com/fhempy/fhempy/pull/410),
  [`835ec0f`](https://github.com/fhempy/fhempy/commit/835ec0fa5cac54a09402ccce79329635562b43f6))

- **deps-dev**: Bump bluetooth-auto-recovery from 1.4.1 to 1.4.2
  ([#411](https://github.com/fhempy/fhempy/pull/411),
  [`ab92f18`](https://github.com/fhempy/fhempy/commit/ab92f188fe151c5263d48139d77a38c1873f630b))

- **deps-dev**: Bump gitpython from 3.1.41 to 3.1.43
  ([#415](https://github.com/fhempy/fhempy/pull/415),
  [`8e0bb34`](https://github.com/fhempy/fhempy/commit/8e0bb34c1efeca720763a7d4056e26c48526dafe))

- **deps-dev**: Bump meross-iot from 0.4.6.2 to 0.4.7.1
  ([#413](https://github.com/fhempy/fhempy/pull/413),
  [`232c0e1`](https://github.com/fhempy/fhempy/commit/232c0e184ea768045eaffe6a6a84035eb8c0c809))

- **deps-dev**: Bump playwright from 1.42.0 to 1.43.0
  ([#409](https://github.com/fhempy/fhempy/pull/409),
  [`5aa5a0d`](https://github.com/fhempy/fhempy/commit/5aa5a0db45cce14b1a302866b9931af65215c39f))

- **deps-dev**: Bump setuptools from 69.2.0 to 69.5.1
  ([#408](https://github.com/fhempy/fhempy/pull/408),
  [`fbcf8d6`](https://github.com/fhempy/fhempy/commit/fbcf8d6348fb3b46b8535f01fc4e4e440dea4283))


## v0.1.740 (2024-04-20)

### Bug Fixes

- **github_backup**: Fix SVG location
  ([`31e861c`](https://github.com/fhempy/fhempy/commit/31e861c61f88e9259076137bb75c81201e2a8d47))


## v0.1.739 (2024-04-20)

### Bug Fixes

- **github_backup**: Fix backup of files
  ([`7918a3e`](https://github.com/fhempy/fhempy/commit/7918a3eb0aa6128e592a87ec97bd3cb1c93091b4))

### Chores

- Add recommendation for python 3.11
  ([`541735f`](https://github.com/fhempy/fhempy/commit/541735f646b12ff5824d10878c948a8725af4d62))

- **deps**: Bump aiohttp from 3.9.3 to 3.9.5 ([#406](https://github.com/fhempy/fhempy/pull/406),
  [`57d2017`](https://github.com/fhempy/fhempy/commit/57d201727503ca11b2c6ebbf11e9e72d45c04d7d))

- **deps**: Bump idna from 3.6 to 3.7 ([#402](https://github.com/fhempy/fhempy/pull/402),
  [`cd11e8c`](https://github.com/fhempy/fhempy/commit/cd11e8c10aa4c590d7631b1bcbe3e1d7220c6fe9))

- **deps**: Bump python-semantic-release/python-semantic-release
  ([#403](https://github.com/fhempy/fhempy/pull/403),
  [`63831fb`](https://github.com/fhempy/fhempy/commit/63831fbf2df9d76b95babe1c91267046cfb97190))

- **deps-dev**: Bump luma-led-matrix from 1.7.0 to 1.7.1
  ([#400](https://github.com/fhempy/fhempy/pull/400),
  [`dc9d88e`](https://github.com/fhempy/fhempy/commit/dc9d88e24952bc034a25951a3c4f513966faabb5))

- **deps-dev**: Bump lxml from 5.1.0 to 5.2.1 ([#395](https://github.com/fhempy/fhempy/pull/395),
  [`d3d8a52`](https://github.com/fhempy/fhempy/commit/d3d8a529ce1b9d7095aa328ef906cc2841e2a135))


## v0.1.738 (2024-04-14)

### Bug Fixes

- **tibber**: Fix tibber version
  ([`2eb9729`](https://github.com/fhempy/fhempy/commit/2eb9729886fde1294935a2078c624d60e2778da7))


## v0.1.737 (2024-04-12)

### Bug Fixes

- **prusalink**: Fix connection with httpx
  ([`b1f311d`](https://github.com/fhempy/fhempy/commit/b1f311d7d9114792cb47d243f95b75e07813fe5f))

- **prusalink**: Remove state value
  ([`e3e4238`](https://github.com/fhempy/fhempy/commit/e3e4238020853056811dc150fffeb116319eb16c))

### Chores

- Fix httpx dependency
  ([`6006efa`](https://github.com/fhempy/fhempy/commit/6006efaa05343cdd7e56c1b7d08720e2a62314ff))

- **deps-dev**: Bump bluetooth-auto-recovery from 1.3.0 to 1.4.0
  ([#401](https://github.com/fhempy/fhempy/pull/401),
  [`59883b4`](https://github.com/fhempy/fhempy/commit/59883b4f240e1be84f48da344887b929d5631cdb))


## v0.1.736 (2024-04-09)

### Bug Fixes

- **piclock**: Fix text_size return value
  ([`2c8646d`](https://github.com/fhempy/fhempy/commit/2c8646d29bb2a3e408da0479c0d5760b964db3cc))


## v0.1.735 (2024-04-09)

### Bug Fixes

- **piclock**: Fix textsize => textlength
  ([`ffd4bff`](https://github.com/fhempy/fhempy/commit/ffd4bff18ffe25ca228228c903806a23df99259e))

### Chores

- **deps**: Bump python-semantic-release/python-semantic-release
  ([#396](https://github.com/fhempy/fhempy/pull/396),
  [`a3373c6`](https://github.com/fhempy/fhempy/commit/a3373c679045a2917f48a2b7905d81cd1230da29))

- **deps-dev**: Bump esphome from 2024.3.1 to 2024.3.2
  ([#394](https://github.com/fhempy/fhempy/pull/394),
  [`a890c43`](https://github.com/fhempy/fhempy/commit/a890c43217289e290909220af0be94d96d8867e0))

- **deps-dev**: Bump tox from 4.14.1 to 4.14.2 ([#397](https://github.com/fhempy/fhempy/pull/397),
  [`5ec54d2`](https://github.com/fhempy/fhempy/commit/5ec54d24eb82f14923f343201beb6f9f75392b20))


## v0.1.734 (2024-04-08)

### Bug Fixes

- **tibber**: Fix integration ([#399](https://github.com/fhempy/fhempy/pull/399),
  [`7eb60c2`](https://github.com/fhempy/fhempy/commit/7eb60c2c5e5743200fd076a247f263123e9ca342))


## v0.1.733 (2024-04-07)

### Bug Fixes

- **homekit**: Update values before update_readings
  ([`2175e96`](https://github.com/fhempy/fhempy/commit/2175e96879f1b963a3ec63a264e7e3c9595484b1))


## v0.1.732 (2024-04-06)

### Bug Fixes

- **esphome**: Fix startup in certain conditions
  ([`4cdd9ac`](https://github.com/fhempy/fhempy/commit/4cdd9acce5e7250e2a3a133ec748d1a992083dc5))


## v0.1.731 (2024-04-06)

### Bug Fixes

- **alphaess**: Fixed usage info in readme and FHEM info
  ([#388](https://github.com/fhempy/fhempy/pull/388),
  [`be634ec`](https://github.com/fhempy/fhempy/commit/be634ec7f86e77d5130f0a128e43e737789a5716))

- **fhempy**: Update dependencies in toml
  ([`761928d`](https://github.com/fhempy/fhempy/commit/761928daf81c6a95ad9f83b09bbde68ffd8a4597))

### Chores

- Add infos on how to add tuya readings from datapoints
  ([#384](https://github.com/fhempy/fhempy/pull/384),
  [`bf8f182`](https://github.com/fhempy/fhempy/commit/bf8f182d68209f58d26a8a73d1127eeb295c89ca))

* Add infos on how to add tuya readings from datapoints

* typo/formatting

* typo / add fhem command

* add more info for tuya

- Fix dependencies
  ([`4dd4023`](https://github.com/fhempy/fhempy/commit/4dd4023f752509a0c7bbd5a47967cbbb2627f2ba))

- Fix tibber test
  ([`7aa3511`](https://github.com/fhempy/fhempy/commit/7aa3511176bc1b12d537b9f35f084008a0923329))

- Remove pybluez from deps, as it wasn't released yet
  ([`2a4d295`](https://github.com/fhempy/fhempy/commit/2a4d295426bb12e3af5bcb1e8937c2e5442efb27))

- **deps**: Update async-upnp-client requirement from 0.38.1 to 0.38.3
  ([#389](https://github.com/fhempy/fhempy/pull/389),
  [`2c49d43`](https://github.com/fhempy/fhempy/commit/2c49d43d96b38c92a083096e9bfb500e16ae7617))

- **deps**: Update packaging requirement from 23.2 to 24.0
  ([#390](https://github.com/fhempy/fhempy/pull/390),
  [`9f81340`](https://github.com/fhempy/fhempy/commit/9f8134010aeb6513d9913d6218cc4ef6fe512b31))

- **deps-dev**: Bump pillow from 10.2.0 to 10.3.0
  ([#393](https://github.com/fhempy/fhempy/pull/393),
  [`c904492`](https://github.com/fhempy/fhempy/commit/c904492766490eb0a9224a9c65b4318cba4237a6))

- **deps-dev**: Update esphome requirement from ==2024.2.2 to ==2024.3.1
  ([#385](https://github.com/fhempy/fhempy/pull/385),
  [`a0f89c1`](https://github.com/fhempy/fhempy/commit/a0f89c10a9f6237e2bd2b0234515f48733888e16))

- **deps-dev**: Update pyprusalink requirement from ==2.0.1 to ==2.1.1
  ([#386](https://github.com/fhempy/fhempy/pull/386),
  [`7dc6bdd`](https://github.com/fhempy/fhempy/commit/7dc6bddc21b16c7f42797721ac568223dab3c0c3))

- **deps-dev**: Update pytest-env requirement from 1.1.0 to 1.1.3
  ([#387](https://github.com/fhempy/fhempy/pull/387),
  [`0f57879`](https://github.com/fhempy/fhempy/commit/0f578799e6644822e2e94b846f4f5a4cc27a7019))

- **deps-dev**: Update requests-mock requirement from 1.11.0 to 1.12.1
  ([#391](https://github.com/fhempy/fhempy/pull/391),
  [`209038d`](https://github.com/fhempy/fhempy/commit/209038de1a0862e8ff4c78be50b202b051d7837c))

### Features

- **homekit**: Update readings every "interval" seconds, support bool and string set
  ([`7e20713`](https://github.com/fhempy/fhempy/commit/7e20713980408ddad7040a843c543293fd7ebe49))


## v0.1.730 (2024-04-01)

### Chores

- **deps**: Bump python-semantic-release/python-semantic-release
  ([#382](https://github.com/fhempy/fhempy/pull/382),
  [`05b3884`](https://github.com/fhempy/fhempy/commit/05b38845468ab1fe7d0c4c6b6d424965dc849094))

- **deps-dev**: Update hyundai-kia-connect-api requirement from ==3.17.5 to ==3.19.1
  ([#381](https://github.com/fhempy/fhempy/pull/381),
  [`80d5ad1`](https://github.com/fhempy/fhempy/commit/80d5ad18b02f8345f50cebbcde5dc02a224de81b))

- **deps-dev**: Update pytest-mock requirement from 3.12.0 to 3.14.0
  ([#379](https://github.com/fhempy/fhempy/pull/379),
  [`e01570d`](https://github.com/fhempy/fhempy/commit/e01570d30fbb6bd6fbd055b789f7cbe6ea31dbd4))

- **deps-dev**: Update setuptools requirement from ==69.1.1 to ==69.2.0
  ([#380](https://github.com/fhempy/fhempy/pull/380),
  [`fc43440`](https://github.com/fhempy/fhempy/commit/fc4344002a8bfb4f5918e05732aa931adbcf4d76))

### Features

- **alphaesscloud**: Support Alpha Ess inverter cloud API
  ([#383](https://github.com/fhempy/fhempy/pull/383),
  [`013ba36`](https://github.com/fhempy/fhempy/commit/013ba361a0ce70e7dd87a9179bf30c441e430190))


## v0.1.729 (2024-03-31)

### Bug Fixes

- **energie_gv_at**: Fix retry on error
  ([`9b2121c`](https://github.com/fhempy/fhempy/commit/9b2121c4fd6b9c068a3871af1f673556e3c2e5b2))

### Chores

- **deps**: Bump python-semantic-release/python-semantic-release from 9.1.1 to 9.3.1
  ([#375](https://github.com/fhempy/fhempy/pull/375),
  [`7629d81`](https://github.com/fhempy/fhempy/commit/7629d81af2a11d85e3988f5af4b718e7294f9aa3))

- **deps**: Update importlib-metadata requirement from 7.0.1 to 7.1.0
  ([#373](https://github.com/fhempy/fhempy/pull/373),
  [`685e9e9`](https://github.com/fhempy/fhempy/commit/685e9e985785a867b25817a158a186074d09e784))

- **deps**: Update markdown2 requirement from 2.4.12 to 2.4.13
  ([#369](https://github.com/fhempy/fhempy/pull/369),
  [`5f57433`](https://github.com/fhempy/fhempy/commit/5f57433eecd16e0c1a3f6580c275a94943917c98))

- **deps-dev**: Update pytest requirement from 8.0.2 to 8.1.1
  ([#367](https://github.com/fhempy/fhempy/pull/367),
  [`1809032`](https://github.com/fhempy/fhempy/commit/1809032292072a51e2ffd8c4354cc7ae0052edaa))

### Features

- **huawei_modbus**: Add reconnect functionality
  ([`b2bbc3a`](https://github.com/fhempy/fhempy/commit/b2bbc3af0676538678f84dcbb05c97a0382c5c51))


## v0.1.728 (2024-03-20)


## v0.1.727 (2024-03-16)

### Bug Fixes

- **github_backup**: Fix helptext
  ([`e6fc0d0`](https://github.com/fhempy/fhempy/commit/e6fc0d049626f3324789123ad8ce70216e594323))

- **piclock**: Add installation details
  ([`65ea1ba`](https://github.com/fhempy/fhempy/commit/65ea1bac80ab55fbdd705a5f70a4b1e04fdc5d78))

### Chores

- **deps-dev**: Update playwright requirement from ==1.41.2 to ==1.42.0
  ([#364](https://github.com/fhempy/fhempy/pull/364),
  [`27d8532`](https://github.com/fhempy/fhempy/commit/27d8532d3bf885cd41f38ed708fda5f2ad961e85))

- **deps-dev**: Update python-dateutil requirement from ==2.8.2 to ==2.9.0.post0
  ([#363](https://github.com/fhempy/fhempy/pull/363),
  [`90c6886`](https://github.com/fhempy/fhempy/commit/90c68864f256ae34e1be34cdbebcec1b0a44fb1d))

- **deps-dev**: Update setuptools requirement from ==69.0.3 to ==69.1.1
  ([#362](https://github.com/fhempy/fhempy/pull/362),
  [`43f3097`](https://github.com/fhempy/fhempy/commit/43f309752797abeb84d11ae8ba857186af54487d))


## v0.1.726 (2024-03-09)

### Features

- **github_backup**: Backup SVG*.gplot files
  ([`0215ea1`](https://github.com/fhempy/fhempy/commit/0215ea1642b1dd0a3f8d2b3a79e4779d369fbdfc))

- **huawei_modbus**: Support interval attribute
  ([`66b4799`](https://github.com/fhempy/fhempy/commit/66b479994b4f6d71eac9846a9dad7d84ff8fa082))


## v0.1.725 (2024-03-07)

### Bug Fixes

- **esphome**: Update library
  ([`2458be6`](https://github.com/fhempy/fhempy/commit/2458be69c2aeee0abe24f9336d48423d6a0db110))

- **esphome**: Update library
  ([`f48c017`](https://github.com/fhempy/fhempy/commit/f48c0176c9df72d9540bab393277e1f807af6d69))

- **fhempy**: Downgrade cryptography
  ([`ba5f542`](https://github.com/fhempy/fhempy/commit/ba5f542c55f4164d8fbde605bf8144afcc659ee5))

- **fhempy**: Fix cryptography dependency
  ([`0fa5770`](https://github.com/fhempy/fhempy/commit/0fa5770e9353e003232b87718d49245b15032eb0))

- **fhempy**: Prevent adding 127.0.1.1 peer
  ([`dedb8df`](https://github.com/fhempy/fhempy/commit/dedb8df6277edd653f660b5bf08d643e91100219))

- **fhempy**: Update zeroconf
  ([`b8181c1`](https://github.com/fhempy/fhempy/commit/b8181c1fa71ff92928ef9d4746b99b764decf60f))

### Chores

- **deps-dev**: Update goodwe requirement from ==0.3.0 to ==0.3.1
  ([#357](https://github.com/fhempy/fhempy/pull/357),
  [`a4b8b32`](https://github.com/fhempy/fhempy/commit/a4b8b32e08e1d58a23aed4898b4dfcb1278b3450))

- **deps-dev**: Update hyundai-kia-connect-api requirement from ==3.17.3 to ==3.17.5
  ([#358](https://github.com/fhempy/fhempy/pull/358),
  [`7fcf6e4`](https://github.com/fhempy/fhempy/commit/7fcf6e4c52f8291488be381b2c273cf41ac78c97))

- **deps-dev**: Update tox requirement from 4.12.1 to 4.14.1
  ([#361](https://github.com/fhempy/fhempy/pull/361),
  [`397a418`](https://github.com/fhempy/fhempy/commit/397a41818e85e87358d23e327aeb894e1430848b))

### Features

- **fhempy**: Inform about pairing process
  ([`1486dad`](https://github.com/fhempy/fhempy/commit/1486dada37c83e49870223499248cf38e3646d5a))


## v0.1.724 (2024-03-01)

### Chores

- **deps**: Bump python-semantic-release/python-semantic-release
  ([#348](https://github.com/fhempy/fhempy/pull/348),
  [`e32c637`](https://github.com/fhempy/fhempy/commit/e32c637adbfff3ae831b43371e0cae0e9405bf0f))

- **deps**: Bump python-semantic-release/python-semantic-release
  ([#351](https://github.com/fhempy/fhempy/pull/351),
  [`35bfd52`](https://github.com/fhempy/fhempy/commit/35bfd52b62204654e6a0ee857d13a235d798d7d3))

- **deps**: Bump shogo82148/actions-setup-perl from 1.28.0 to 1.29.0
  ([#349](https://github.com/fhempy/fhempy/pull/349),
  [`a06a8b6`](https://github.com/fhempy/fhempy/commit/a06a8b6c7a876435c55c19b6e3b5f7f4fc7fed68))

- **deps-dev**: Update cryptography requirement from ==42.0.2 to ==42.0.5
  ([#354](https://github.com/fhempy/fhempy/pull/354),
  [`38a81e3`](https://github.com/fhempy/fhempy/commit/38a81e37c607e2bbf96137e45b157536048caa26))

- **deps-dev**: Update meross-iot requirement from ==0.4.6.0 to ==0.4.6.2
  ([#346](https://github.com/fhempy/fhempy/pull/346),
  [`620cf69`](https://github.com/fhempy/fhempy/commit/620cf69b4851a3ab3d2235d8b84c97966f802d53))

- **deps-dev**: Update playwright requirement from ==1.41.1 to ==1.41.2
  ([#345](https://github.com/fhempy/fhempy/pull/345),
  [`c48c60c`](https://github.com/fhempy/fhempy/commit/c48c60c4a98ec136be8306ab56e0320863734cc6))

- **deps-dev**: Update pytest requirement from 8.0.0 to 8.0.2
  ([#352](https://github.com/fhempy/fhempy/pull/352),
  [`e3a06c8`](https://github.com/fhempy/fhempy/commit/e3a06c8e41471cf991f2e2f88ec2f8e3b639c807))

- **deps-dev**: Update pytest-mock requirement from 3.11.1 to 3.12.0
  ([#347](https://github.com/fhempy/fhempy/pull/347),
  [`2a7a11e`](https://github.com/fhempy/fhempy/commit/2a7a11e5fdb2197d0c0264ab06fd304339812449))

- **deps-dev**: Update pytz requirement from ==2023.3.post1 to ==2024.1
  ([#353](https://github.com/fhempy/fhempy/pull/353),
  [`53249a6`](https://github.com/fhempy/fhempy/commit/53249a6715ea058ff326746417902628a54a4703))

### Features

- **meross**: Add power, voltage, current readings
  ([`5456fe8`](https://github.com/fhempy/fhempy/commit/5456fe8a581cd7688234385d7851d4a269501e03))


## v0.1.723 (2024-02-17)

### Bug Fixes

- **fhempy**: Add bluetoothctl exit in case of pairing failed
  ([`5ddba8e`](https://github.com/fhempy/fhempy/commit/5ddba8e1294784bd504945fc03a28c72f93675de))

- **fhempy**: Properly handle expect timeout
  ([`b8a1689`](https://github.com/fhempy/fhempy/commit/b8a16899d87d61cb6ed861cd6be4a2920e16b283))

- **fhempy**: Set connection reading to pairing during pairing process
  ([`f10d7cd`](https://github.com/fhempy/fhempy/commit/f10d7cdc32813f3e041bd7cfc0c2da3c40e6a3e7))

- **tuya_smartlife**: Fix save token call
  ([`af37fbd`](https://github.com/fhempy/fhempy/commit/af37fbd43ddc62697c0122dba3b7c55fefb81a81))


## v0.1.722 (2024-02-16)

### Bug Fixes

- **eq3bt**: Fix schedule iteration error
  ([`e826fdf`](https://github.com/fhempy/fhempy/commit/e826fdf26915e41845abcb791483a8d516349758))

- **fhempy**: Add connection_paired reading for bluetooth connections
  ([`2d99f0c`](https://github.com/fhempy/fhempy/commit/2d99f0cc70fdeeb00c25118ebca16fe172f0d090))

- **tuya_smartlife**: Add cryptography dependency
  ([`07add41`](https://github.com/fhempy/fhempy/commit/07add41deeae0fa29390b66cde6b9d020465b75b))

### Chores

- **deps**: Bump fhem/fhem-controls-actions from V2.2.1 to 2.3.0
  ([#336](https://github.com/fhempy/fhempy/pull/336),
  [`ce93812`](https://github.com/fhempy/fhempy/commit/ce9381213d98f6c3d3694ec333c8829af9f48a47))

- **deps**: Bump python-semantic-release/python-semantic-release
  ([#335](https://github.com/fhempy/fhempy/pull/335),
  [`a8faebf`](https://github.com/fhempy/fhempy/commit/a8faebf53fb6f934bd7a3f9a3c765c3f91830990))

- **deps-dev**: Update cryptography requirement from ==41.0.7 to ==42.0.2
  ([#328](https://github.com/fhempy/fhempy/pull/328),
  [`a7d31f8`](https://github.com/fhempy/fhempy/commit/a7d31f8a12f7b625f81d007bced42c855fac57a7))

- **deps-dev**: Update goodwe requirement from ==0.2.33 to ==0.3.0
  ([#329](https://github.com/fhempy/fhempy/pull/329),
  [`4fc42b0`](https://github.com/fhempy/fhempy/commit/4fc42b03673644f1e9fc88ce541d691a491f184a))

- **deps-dev**: Update hyundai-kia-connect-api requirement from ==3.13.2 to ==3.17.3
  ([#342](https://github.com/fhempy/fhempy/pull/342),
  [`2eaba7a`](https://github.com/fhempy/fhempy/commit/2eaba7a9662bb8c82f11ac16008ce33f7c9fa67d))

- **deps-dev**: Update pytest requirement from ^7.4.2 to >=7.4.2,<9.0.0
  ([#320](https://github.com/fhempy/fhempy/pull/320),
  [`129d8db`](https://github.com/fhempy/fhempy/commit/129d8db49b8e5e67f070fda8939dcb6cc35785f4))

- **deps-dev**: Update skodaconnect requirement from ==1.3.9 to ==1.3.10
  ([#343](https://github.com/fhempy/fhempy/pull/343),
  [`be9d2d7`](https://github.com/fhempy/fhempy/commit/be9d2d7b8775cf9057aed41c2415debac612422b))

- **deps-dev**: Update tox requirement from 4.11.3 to 4.12.1
  ([#341](https://github.com/fhempy/fhempy/pull/341),
  [`bd7d8dc`](https://github.com/fhempy/fhempy/commit/bd7d8dc3aa692c3f7d434d1a033ac1502b53ed01))


## v0.1.721 (2024-02-14)

### Bug Fixes

- **fhempy**: Fix bluetooth passkey handling
  ([`0a98d7e`](https://github.com/fhempy/fhempy/commit/0a98d7e3042bb01d4f43fd371571bacd08f0d516))


## v0.1.720 (2024-02-14)

### Bug Fixes

- **bt_presence**: Fix readme ([#332](https://github.com/fhempy/fhempy/pull/332),
  [`7e0149a`](https://github.com/fhempy/fhempy/commit/7e0149a28f52eadcdecaf3d40ab68addbff37cb1))

- **fhempy**: Add check for "devices Paired"
  ([`243436b`](https://github.com/fhempy/fhempy/commit/243436b5d4d75fa9f0afa6148f300fd61d73f79c))

- **fhempy**: Fix peer installation
  ([`45d06ae`](https://github.com/fhempy/fhempy/commit/45d06ae518508fa1ee6776aa0867701d822a526a))

### Chores

- Code style fixes
  ([`3a452e0`](https://github.com/fhempy/fhempy/commit/3a452e08d6f4ebbdc5188f86d9e2e448f1b67011))


## v0.1.719 (2024-02-08)

### Bug Fixes

- **fhempy**: Disable pairing
  ([`72b3b93`](https://github.com/fhempy/fhempy/commit/72b3b9322e2977dfb5f8eb0fefe5a8987afd5621))

- **fhempy**: Fix pairing procedure
  ([`0a55dfe`](https://github.com/fhempy/fhempy/commit/0a55dfe280a1a7df7703c9520a5d7a58a3b2eb77))


## v0.1.718 (2024-02-05)

### Bug Fixes

- **esphome**: Try to run esphome from PATH first
  ([`c982c75`](https://github.com/fhempy/fhempy/commit/c982c753df3947f17ce097c6cc90c771b92d335b))

### Chores

- Set dev dependencies to specific version
  ([`26a86fb`](https://github.com/fhempy/fhempy/commit/26a86fb6d46730edd81f15302d56e041d1a76b34))

- **deps**: Bump shogo82148/actions-setup-perl from 1.27.0 to 1.28.0
  ([#326](https://github.com/fhempy/fhempy/pull/326),
  [`d8f38fb`](https://github.com/fhempy/fhempy/commit/d8f38fb116c6a012bc107986219d589932a1d67c))

- **deps**: Update aiohttp requirement from 3.9.1 to 3.9.3
  ([#324](https://github.com/fhempy/fhempy/pull/324),
  [`386fa80`](https://github.com/fhempy/fhempy/commit/386fa80c67b1c8ee8da5de106caa2b5f49c22e93))

- **deps**: Update async-upnp-client requirement from 0.38.0 to 0.38.1
  ([#319](https://github.com/fhempy/fhempy/pull/319),
  [`1284e7e`](https://github.com/fhempy/fhempy/commit/1284e7e8c4f2805bf6d8f8534131879d7f1cd742))

- **deps-dev**: Update hyundai-kia-connect-api requirement from ==3.12.0 to ==3.13.2
  ([#321](https://github.com/fhempy/fhempy/pull/321),
  [`ee477e9`](https://github.com/fhempy/fhempy/commit/ee477e913612ae8f51ad22f68efd1a55762f5c86))

- **deps-dev**: Update playwright requirement from ==1.41.0 to ==1.41.1
  ([#317](https://github.com/fhempy/fhempy/pull/317),
  [`7e3a6b8`](https://github.com/fhempy/fhempy/commit/7e3a6b83a614e7512acf2c3ec05a9be74c90fe93))

- **deps-dev**: Update pytest-env requirement from 1.0.1 to 1.1.0
  ([#322](https://github.com/fhempy/fhempy/pull/322),
  [`c9bd78e`](https://github.com/fhempy/fhempy/commit/c9bd78ee610bf6aba7c8ff3eabd5e5d14341c3da))

### Features

- Tuya SmartLife integration ([#327](https://github.com/fhempy/fhempy/pull/327),
  [`7325034`](https://github.com/fhempy/fhempy/commit/73250347a78a730f3af1e949139f0ae150b06228))

This integration is based on the SmartLife SDK from Tuya. You need to have all your devices in the
  SmartLife app to use it.


## v0.1.717 (2024-01-28)

### Bug Fixes

- **esphome**: Update esphome ([#315](https://github.com/fhempy/fhempy/pull/315),
  [`220fd97`](https://github.com/fhempy/fhempy/commit/220fd9724d68c8004946efe39adf5d40d120f67c))

### Chores

- **deps**: Bump importlib-metadata from 7.0.0 to 7.0.1
  ([#312](https://github.com/fhempy/fhempy/pull/312),
  [`e1aeb92`](https://github.com/fhempy/fhempy/commit/e1aeb92c34fa6afe75a9263cdf18b91c113f8917))


## v0.1.716 (2024-01-24)

### Bug Fixes

- **fhempy**: Fix return value if no addr available
  ([`5ee0c62`](https://github.com/fhempy/fhempy/commit/5ee0c620450ab68c38ee87bef454651e8fb8ef86))

- **fhempy**: Set state to "connected (no notifications)" if only notifications fail to subscribe
  ([`b81b67a`](https://github.com/fhempy/fhempy/commit/b81b67ad18328589b2f6f6067ed2806ea1c666d8))


## v0.1.715 (2024-01-24)

### Bug Fixes

- **eq3bt**: Fix notification lock
  ([`0bf270c`](https://github.com/fhempy/fhempy/commit/0bf270c40a8fbba064410ad28c4b8890eb731efa))


## v0.1.714 (2024-01-21)

### Features

- **github_restore**: Restore your github backup with this module
  ([`c179425`](https://github.com/fhempy/fhempy/commit/c1794255bbf5a748b3a4ae7ce2f592c13f17fbc7))


## v0.1.713 (2024-01-21)

### Bug Fixes

- **fhempy**: Do bluetooth checks for pairing and conf only when required
  ([`cb8d956`](https://github.com/fhempy/fhempy/commit/cb8d9567e96a3572f02da20a37b6d62ad9b71716))

- **fhempy**: Fix -b argument for bind
  ([`23d2a74`](https://github.com/fhempy/fhempy/commit/23d2a7408492c9cdf88fb6dd1437a71486b84433))


## v0.1.712 (2024-01-21)

### Bug Fixes

- **eq3bt**: Fix if rfkill is not working ([#311](https://github.com/fhempy/fhempy/pull/311),
  [`002ff8b`](https://github.com/fhempy/fhempy/commit/002ff8ba67e7545d5975746c9c08912fba5e05c5))


## v0.1.711 (2024-01-21)

### Bug Fixes

- **eq3bt**: Add notification lock and fix pin usage
  ([#311](https://github.com/fhempy/fhempy/pull/311),
  [`a8072ba`](https://github.com/fhempy/fhempy/commit/a8072ba86105670c91e01c54029a7626d9408b62))

### Chores

- **deps-dev**: Update esphome requirement from ==2023.12.6 to ==2023.12.7
  ([#309](https://github.com/fhempy/fhempy/pull/309),
  [`f2a1123`](https://github.com/fhempy/fhempy/commit/f2a1123b5071abfb584fa94e2f14b87e09a2e8b7))

### Features

- **eq3bt**: Add pairing pin to define
  ([`1b9d8ec`](https://github.com/fhempy/fhempy/commit/1b9d8ec37bf7a6f89fb02319935328436e95c4ed))


## v0.1.710 (2024-01-20)

### Bug Fixes

- **eq3bt**: Fix bt connection
  ([`15d430f`](https://github.com/fhempy/fhempy/commit/15d430f8b0ea57ccaf95efc2760530be296bde25))

- **piclock**: Fix brightness on startup
  ([`ed6a92c`](https://github.com/fhempy/fhempy/commit/ed6a92c68da2a65a502d148e336680212b17c45c))


## v0.1.709 (2024-01-20)

### Bug Fixes

- **fhempy**: Fix lock
  ([`8a1b0e2`](https://github.com/fhempy/fhempy/commit/8a1b0e2871c5fd519aee0ed2767e8d677a848c76))


## v0.1.708 (2024-01-20)

### Bug Fixes

- **fhempy**: Do not run bluetoothctl in parallel
  ([`33fb4d0`](https://github.com/fhempy/fhempy/commit/33fb4d040b5d9e2ad5ef8181da2f774041ab573a))


## v0.1.707 (2024-01-20)

### Bug Fixes

- **fhempy**: Add missing import
  ([`1bac858`](https://github.com/fhempy/fhempy/commit/1bac85833982b7f9e39e51d0e4f57bb32a361e2d))


## v0.1.706 (2024-01-20)

### Bug Fixes

- **fhempy**: Use getpass instead of os
  ([`5c8e4fc`](https://github.com/fhempy/fhempy/commit/5c8e4fc0310acf872f72b213a5d444eee1016ad7))


## v0.1.705 (2024-01-20)

### Bug Fixes

- **fhempy**: Add aiofiles, pexpect for bluetooth pairing
  ([`017c7dc`](https://github.com/fhempy/fhempy/commit/017c7dcfe70399b69a1c761e11974f4769ebf6f2))

### Features

- **eq3bt**: Add pairing functionality with PIN
  ([`9a41859`](https://github.com/fhempy/fhempy/commit/9a418598aa24b6238b4ab0b71b220b6c37b07a14))

- **fhempy**: Add bluetooth pairing function
  ([`978a375`](https://github.com/fhempy/fhempy/commit/978a3751f8ab4d09ec7bffb2a8ef922b3d600399))


## v0.1.704 (2024-01-19)

### Bug Fixes

- **piclock**: Add piclock dependencies
  ([`50516ac`](https://github.com/fhempy/fhempy/commit/50516acc4d517a82acb0f9e3ff79e908b20654b7))

### Chores

- Do not run rpi tests
  ([`f4c7865`](https://github.com/fhempy/fhempy/commit/f4c7865c151180570490d84965faf995eb9895e7))

- Fix rpi.gpio dependency
  ([`69cf7c6`](https://github.com/fhempy/fhempy/commit/69cf7c62b9c836c2ebea21cd4a00498327781cb5))

- Try to fix luma dependency
  ([`b109fb2`](https://github.com/fhempy/fhempy/commit/b109fb2fad4377189fb70adc7ef44d37b25cad47))

### Features

- **piclock**: Create MAX7219 based clock with this module
  ([`b8b4126`](https://github.com/fhempy/fhempy/commit/b8b41264eb966557fc80a63a34f735c3fdcd2835))


## v0.1.703 (2024-01-19)

### Bug Fixes

- **fhempy**: Fix bind parameter ([#295](https://github.com/fhempy/fhempy/pull/295),
  [`cb8b525`](https://github.com/fhempy/fhempy/commit/cb8b525f348b2ff6bb300bdb9845934c69c4e98b))

### Chores

- **deps-dev**: Update playwright requirement from ==1.40.0 to ==1.41.0
  ([#307](https://github.com/fhempy/fhempy/pull/307),
  [`fd21751`](https://github.com/fhempy/fhempy/commit/fd21751f1c8cb1a9ddc8828d68b425575bf9709a))


## v0.1.702 (2024-01-18)

### Bug Fixes

- **skodaconnect**: Support target temperature in 0.5 steps
  ([#308](https://github.com/fhempy/fhempy/pull/308),
  [`11d1c68`](https://github.com/fhempy/fhempy/commit/11d1c6847513d688443bb845f227ef2a3d623e80))

### Chores

- **deps-dev**: Update beautifulsoup4 requirement from ==4.12.2 to ==4.12.3
  ([#306](https://github.com/fhempy/fhempy/pull/306),
  [`e40306b`](https://github.com/fhempy/fhempy/commit/e40306b3b501e88c40b03fed9e7060c97f63eb55))

- **deps-dev**: Update esphome requirement from ==2023.12.5 to ==2023.12.6
  ([#304](https://github.com/fhempy/fhempy/pull/304),
  [`9ef45ca`](https://github.com/fhempy/fhempy/commit/9ef45cad1ff005e8829f693fa35d742abf005fde))

- **deps-dev**: Update pychromecast requirement from ==13.0.8 to ==13.1.0
  ([#305](https://github.com/fhempy/fhempy/pull/305),
  [`dc3e116`](https://github.com/fhempy/fhempy/commit/dc3e1165fe0c436790c3532baa572a24f1e28cd9))


## v0.1.701 (2024-01-17)

### Features

- **fhempy**: Specify bind ip address with -b parameter
  ([`09945e9`](https://github.com/fhempy/fhempy/commit/09945e9ada051c0498734d037673a4c3bc395c2a))


## v0.1.700 (2024-01-14)

### Bug Fixes

- **goodwe**: Fix get_enum_name function
  ([`9d57083`](https://github.com/fhempy/fhempy/commit/9d570839586d808a4cc0bbcaeb426e010a18abed))

### Features

- **goodwe**: Add operation_mode reading
  ([`112681c`](https://github.com/fhempy/fhempy/commit/112681c736fd629f8fba912421c2156f66b1786b))

- **tibber**: Add hourly price entries for today and tomorrow
  ([`61ba9f7`](https://github.com/fhempy/fhempy/commit/61ba9f7a5aae33cfb8e167abb210d12045b0c572))


## v0.1.699 (2024-01-13)

### Chores

- **deps**: Update pycryptodomex requirement from 3.19.1 to 3.20.0
  ([#301](https://github.com/fhempy/fhempy/pull/301),
  [`10fc2fb`](https://github.com/fhempy/fhempy/commit/10fc2fb5fc7114fe917a38da8c30f88c1bb76dc4))

- **deps-dev**: Update bluetooth-auto-recovery requirement from ==1.2.3 to ==1.3.0
  ([#302](https://github.com/fhempy/fhempy/pull/302),
  [`33c47b8`](https://github.com/fhempy/fhempy/commit/33c47b8d511bfe201543acfc216a1102fd92cd06))

- **deps-dev**: Update gitpython requirement from ==3.1.40 to ==3.1.41
  ([#300](https://github.com/fhempy/fhempy/pull/300),
  [`f3de32d`](https://github.com/fhempy/fhempy/commit/f3de32d59cb25ab92384e6418b60cb16e49eefca))

### Features

- **goodwe**: Support set_operation_mode
  ([`f68dbd5`](https://github.com/fhempy/fhempy/commit/f68dbd57aa54a76df297e297cad29d0472a76879))


## v0.1.698 (2024-01-10)

### Bug Fixes

- **fhempy**: Fix gen_fhempdev_name ([#298](https://github.com/fhempy/fhempy/pull/298),
  [`98a7b08`](https://github.com/fhempy/fhempy/commit/98a7b08af7e29d18b83984b03378eb8b902830d4))

fhem device name cannot contain `:`

- **homekit**: Save pairing_data as json ([#297](https://github.com/fhempy/fhempy/pull/297),
  [`16f88ee`](https://github.com/fhempy/fhempy/commit/16f88eeac4bac95b60ff65e186f5f7ed93fdc898))

### Chores

- Update DEVELOPMENT.md ([#296](https://github.com/fhempy/fhempy/pull/296),
  [`c67040a`](https://github.com/fhempy/fhempy/commit/c67040aae6650865b7a79fffe37cfa51b6e09970))

- **deps-dev**: Update lxml requirement from ==5.0.1 to ==5.1.0
  ([#294](https://github.com/fhempy/fhempy/pull/294),
  [`e20809d`](https://github.com/fhempy/fhempy/commit/e20809d5595569b3def9aebb38ca166e38a2afca))


## v0.1.697 (2024-01-08)

### Bug Fixes

- **homekit**: Fix await ([#292](https://github.com/fhempy/fhempy/pull/292),
  [`c108fcb`](https://github.com/fhempy/fhempy/commit/c108fcb95d9f05116cb8dc8a86ced852f26c4146))

### Chores

- **deps**: Bump python-semantic-release/python-semantic-release
  ([#288](https://github.com/fhempy/fhempy/pull/288),
  [`cc0162f`](https://github.com/fhempy/fhempy/commit/cc0162fafcfab692ee56611812cd49eeded181d9))

- **deps-dev**: Update hyundai-kia-connect-api requirement from ==3.11.4 to ==3.12.0
  ([#290](https://github.com/fhempy/fhempy/pull/290),
  [`d7cec1b`](https://github.com/fhempy/fhempy/commit/d7cec1b066439cb6db599f9175136247b9d671e8))

- **deps-dev**: Update lxml requirement from ==5.0.0 to ==5.0.1
  ([#289](https://github.com/fhempy/fhempy/pull/289),
  [`d404eb5`](https://github.com/fhempy/fhempy/commit/d404eb56eea83a4d0e616babfb91be2b36ceb9d0))


## v0.1.696 (2024-01-07)

### Bug Fixes

- **github_backup**: Add coordinator_backup.json for z2m
  ([`8f880ac`](https://github.com/fhempy/fhempy/commit/8f880acdf2481afa70fc511b222167923982d4c4))

- **github_backup**: Add further z2m files
  ([`458e85e`](https://github.com/fhempy/fhempy/commit/458e85e2b3b13f255cafdbc0cc81b414b9d27f2c))


## v0.1.695 (2024-01-05)

### Chores

- Add issue msg
  ([`e1cdcec`](https://github.com/fhempy/fhempy/commit/e1cdcec852aa8699e3cb7be70417243c65fcfe47))

- **deps**: Bump shogo82148/actions-setup-perl from 1.26.0 to 1.27.0
  ([#284](https://github.com/fhempy/fhempy/pull/284),
  [`2f684c5`](https://github.com/fhempy/fhempy/commit/2f684c5021e86deb5e3209edc5ccf5991401006f))

- **deps**: Update pycryptodomex requirement from 3.19.0 to 3.19.1
  ([#281](https://github.com/fhempy/fhempy/pull/281),
  [`161d21e`](https://github.com/fhempy/fhempy/commit/161d21e82aa0f5be13e67f8d769030870d0b78b3))

- **deps-dev**: Update hyundai-kia-connect-api requirement from ==3.11.2 to ==3.11.3
  ([#279](https://github.com/fhempy/fhempy/pull/279),
  [`c754505`](https://github.com/fhempy/fhempy/commit/c7545059613100764bd762b49255e7f6711f7352))

- **deps-dev**: Update hyundai-kia-connect-api requirement from ==3.11.3 to ==3.11.4
  ([#280](https://github.com/fhempy/fhempy/pull/280),
  [`0eb0b32`](https://github.com/fhempy/fhempy/commit/0eb0b32e5851d4ea6fbf092a9d2a5b7b54b7b677))

- **deps-dev**: Update lxml requirement from ==4.9.4 to ==5.0.0
  ([#283](https://github.com/fhempy/fhempy/pull/283),
  [`6073ca6`](https://github.com/fhempy/fhempy/commit/6073ca6ac65a16288094734b1f9666bf0827ed31))

- **deps-dev**: Update mytoyota requirement from ==1.0.0 to ==1.1.0
  ([#286](https://github.com/fhempy/fhempy/pull/286),
  [`4fda236`](https://github.com/fhempy/fhempy/commit/4fda23617f2a9cf6f03af8190f6b3a5cf077d5bc))

- **deps-dev**: Update opencv-python-headless requirement from ==4.8.1.78 to ==4.9.0.80
  ([#282](https://github.com/fhempy/fhempy/pull/282),
  [`1f9ae51`](https://github.com/fhempy/fhempy/commit/1f9ae5143c0d53aa9a9ae55fef16a52130806f0b))

- **deps-dev**: Update pyprusalink requirement from ==2.0.0 to ==2.0.1
  ([#276](https://github.com/fhempy/fhempy/pull/276),
  [`5174c25`](https://github.com/fhempy/fhempy/commit/5174c25e6fd84258e01b9aa3e5f638503ebc3f92))

- **deps-dev**: Update xmodem requirement from ==0.4.6 to ==0.4.7
  ([#277](https://github.com/fhempy/fhempy/pull/277),
  [`3bdbfbf`](https://github.com/fhempy/fhempy/commit/3bdbfbfe649212f0542400f7115f95a8b5660138))


## v0.1.694 (2023-12-27)

### Bug Fixes

- **meross**: Fix meross login
  ([`fb7be37`](https://github.com/fhempy/fhempy/commit/fb7be3707d582da6ebc72411a6f1819228bb0893))

- **tibber**: Fix testcase
  ([`ffbe1cf`](https://github.com/fhempy/fhempy/commit/ffbe1cf768a11fa3acad6d3c404a2eb4bdd137ea))

### Chores

- **deps**: Update importlib-metadata requirement from 7.0.0 to 7.0.1
  ([#271](https://github.com/fhempy/fhempy/pull/271),
  [`d8d9840`](https://github.com/fhempy/fhempy/commit/d8d9840bfd1e0e555345bfc02a802c5298635ca2))

Updates the requirements on [importlib-metadata](https://github.com/python/importlib_metadata) to
  permit the latest version. - [Release
  notes](https://github.com/python/importlib_metadata/releases) -
  [Changelog](https://github.com/python/importlib_metadata/blob/main/NEWS.rst) -
  [Commits](https://github.com/python/importlib_metadata/compare/v7.0.0...v7.0.1)

--- updated-dependencies: - dependency-name: importlib-metadata dependency-type: direct:production

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps-dev**: Bump aioblescan from 0.2.12 to 0.2.14
  ([#263](https://github.com/fhempy/fhempy/pull/263),
  [`5bf225c`](https://github.com/fhempy/fhempy/commit/5bf225c9e8a75880b9b965b59e6de9afdf64002b))

* chore(deps-dev): bump aioblescan from 0.2.12 to 0.2.14

Bumps [aioblescan](https://github.com/frawau/aioblescan) from 0.2.12 to 0.2.14. - [Release
  notes](https://github.com/frawau/aioblescan/releases) -
  [Commits](https://github.com/frawau/aioblescan/compare/0.2.12...0.2.14)

--- updated-dependencies: - dependency-name: aioblescan dependency-type: direct:development

update-type: version-update:semver-patch

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **deps-dev**: Bump bluetooth-auto-recovery from 1.0.3 to 1.2.3
  ([#265](https://github.com/fhempy/fhempy/pull/265),
  [`caec13d`](https://github.com/fhempy/fhempy/commit/caec13dd1f32389ded8f24397efc218df6b70de2))

* chore(deps-dev): bump bluetooth-auto-recovery from 1.0.3 to 1.2.3

Bumps [bluetooth-auto-recovery](https://github.com/bluetooth-devices/bluetooth-auto-recovery) from
  1.0.3 to 1.2.3. - [Release
  notes](https://github.com/bluetooth-devices/bluetooth-auto-recovery/releases) -
  [Changelog](https://github.com/Bluetooth-Devices/bluetooth-auto-recovery/blob/main/CHANGELOG.md) -
  [Commits](https://github.com/bluetooth-devices/bluetooth-auto-recovery/compare/v1.0.3...v1.2.3)

--- updated-dependencies: - dependency-name: bluetooth-auto-recovery dependency-type:
  direct:development

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **deps-dev**: Bump hyundai-kia-connect-api from 3.3.12 to 3.11.2
  ([#262](https://github.com/fhempy/fhempy/pull/262),
  [`4edb9dd`](https://github.com/fhempy/fhempy/commit/4edb9dd0f8792f9728858470e385989718b74eb0))

* chore(deps-dev): bump hyundai-kia-connect-api from 3.3.12 to 3.11.2

Bumps [hyundai-kia-connect-api](https://github.com/fuatakgun/hyundai_kia_connect_api) from 3.3.12 to
  3.11.2. - [Release notes](https://github.com/fuatakgun/hyundai_kia_connect_api/releases) -
  [Commits](https://github.com/fuatakgun/hyundai_kia_connect_api/compare/v3.3.12...v3.11.2)

--- updated-dependencies: - dependency-name: hyundai-kia-connect-api dependency-type:
  direct:development

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **deps-dev**: Bump micloud from 0.5 to 0.6 ([#264](https://github.com/fhempy/fhempy/pull/264),
  [`1724bed`](https://github.com/fhempy/fhempy/commit/1724bedbbe713015e36d94f6c05c067f1804734d))

* chore(deps-dev): bump micloud from 0.5 to 0.6

Bumps [micloud](https://github.com/squachen/micloud) from 0.5 to 0.6. - [Release
  notes](https://github.com/squachen/micloud/releases) -
  [Commits](https://github.com/squachen/micloud/compare/v_0.5...v_0.6)

--- updated-dependencies: - dependency-name: micloud dependency-type: direct:development

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **deps-dev**: Update bleak requirement from ==0.19.5 to ==0.20.2
  ([#272](https://github.com/fhempy/fhempy/pull/272),
  [`50a7819`](https://github.com/fhempy/fhempy/commit/50a7819b8c4e45d0645497a1177e70018bcb79e2))

* chore(deps-dev): update bleak requirement from ==0.19.5 to ==0.20.2

Updates the requirements on [bleak](https://github.com/hbldh/bleak) to permit the latest version. -
  [Release notes](https://github.com/hbldh/bleak/releases) -
  [Changelog](https://github.com/hbldh/bleak/blob/develop/CHANGELOG.rst) -
  [Commits](https://github.com/hbldh/bleak/compare/v0.19.5...v0.20.2)

--- updated-dependencies: - dependency-name: bleak dependency-type: direct:development

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **deps-dev**: Update bleparser requirement from ==2.0.0 to ==3.7.1
  ([#269](https://github.com/fhempy/fhempy/pull/269),
  [`eadb9b6`](https://github.com/fhempy/fhempy/commit/eadb9b62dd346c471c85b1c5ab0f7f4d398d225c))

* chore(deps-dev): update bleparser requirement from ==2.0.0 to ==3.7.1

Updates the requirements on [bleparser](https://github.com/Ernst79/bleparser) to permit the latest
  version. - [Release notes](https://github.com/Ernst79/bleparser/releases) -
  [Commits](https://github.com/Ernst79/bleparser/compare/2.0.0...3.7.1)

--- updated-dependencies: - dependency-name: bleparser dependency-type: direct:development

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **deps-dev**: Update greeclimate requirement from ==1.2.1 to ==1.4.1
  ([#270](https://github.com/fhempy/fhempy/pull/270),
  [`cfc79bb`](https://github.com/fhempy/fhempy/commit/cfc79bbf1c6b34512f17bb7b4aec4b1eb79cb0a7))

* chore(deps-dev): update greeclimate requirement from ==1.2.1 to ==1.4.1

Updates the requirements on [greeclimate](https://github.com/cmroche/greeclimate) to permit the
  latest version. - [Release notes](https://github.com/cmroche/greeclimate/releases) -
  [Changelog](https://github.com/cmroche/greeclimate/blob/master/CHANGELOG.md) -
  [Commits](https://github.com/cmroche/greeclimate/compare/v1.2.1...v1.4.1)

--- updated-dependencies: - dependency-name: greeclimate dependency-type: direct:development

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **deps-dev**: Update ring-doorbell requirement from ==0.8.4 to ==0.8.5
  ([#273](https://github.com/fhempy/fhempy/pull/273),
  [`332845e`](https://github.com/fhempy/fhempy/commit/332845e439d8149f5aff0c1f1b0005bac9d5b018))

* chore(deps-dev): update ring-doorbell requirement

Updates the requirements on [ring-doorbell](https://github.com/tchellomello/python-ring-doorbell) to
  permit the latest version. - [Release
  notes](https://github.com/tchellomello/python-ring-doorbell/releases) -
  [Changelog](https://github.com/tchellomello/python-ring-doorbell/blob/master/CHANGELOG.rst) -
  [Commits](https://github.com/tchellomello/python-ring-doorbell/compare/0.8.4...0.8.5)

--- updated-dependencies: - dependency-name: ring-doorbell dependency-type: direct:development

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>


## v0.1.693 (2023-12-25)

### Bug Fixes

- **tibber**: Fix realtime data
  ([`7644815`](https://github.com/fhempy/fhempy/commit/764481545404240c9b5d8b519b922917bd7d0cfb))

### Chores

- Fix version detection
  ([`b5e1c3e`](https://github.com/fhempy/fhempy/commit/b5e1c3e91cdaa550aed21493ee100d05176ee8eb))

- Remove dependency sync with lock file
  ([`9af3f32`](https://github.com/fhempy/fhempy/commit/9af3f3289294fc321e0595fb3aac66736b9ceec8))

- Remove lock file to prevent dependency locking
  ([`051eaf3`](https://github.com/fhempy/fhempy/commit/051eaf34f816627dfaa0a6ab950c85424792027e))

- Update dependencies
  ([`4e0d4a8`](https://github.com/fhempy/fhempy/commit/4e0d4a86aff5c4db98b53d378190fdb1daeaae55))


## v0.1.692 (2023-12-25)

### Chores

- Add ifaddr zeroconf dependency
  ([`7b0322a`](https://github.com/fhempy/fhempy/commit/7b0322a262d65241d0a26d40896863588cab9421))

- Update zeroconf and websockets
  ([`6beb29c`](https://github.com/fhempy/fhempy/commit/6beb29c00a885e7892e8bd31d9a17c904d4de707))


## v0.1.691 (2023-12-25)

### Bug Fixes

- **tibber**: Fix testcase
  ([`395e8ca`](https://github.com/fhempy/fhempy/commit/395e8caa601b0d93f2bd81b394238bb24e8a1322))

- **tibber**: Fix testcase
  ([`5b70aa5`](https://github.com/fhempy/fhempy/commit/5b70aa5c8fa92c2be443155119f3f9d2f95a1d7c))

### Chores

- Add python scripts to manage dependencies
  ([`7a3eb5a`](https://github.com/fhempy/fhempy/commit/7a3eb5a374d6735681fb730ed5bdff17682ff6a3))

- Always run tests
  ([`6ffd391`](https://github.com/fhempy/fhempy/commit/6ffd39166436b5de3bde38ee9dea1fd1d029af33))

- Another test for dependency updates
  ([`cf1f5be`](https://github.com/fhempy/fhempy/commit/cf1f5be022e811f633cec20a7d38bae8f67cdaea))

- Another test to update dependencies
  ([`1caea02`](https://github.com/fhempy/fhempy/commit/1caea02a9ca8a82d66018d246377ff18c0869917))

- Another try to push changes
  ([`d244716`](https://github.com/fhempy/fhempy/commit/d244716aab10e0d72a536a53a816a7170207e93e))

- Another workflow test
  ([`7a9b99b`](https://github.com/fhempy/fhempy/commit/7a9b99b1921cb9be4325b1f6dce5f55d23cc2369))

- Change permissions
  ([`0b08d86`](https://github.com/fhempy/fhempy/commit/0b08d8672b52679fa9faa878b1125b0d104ac7ce))

- Dep update fixes
  ([`b5f8363`](https://github.com/fhempy/fhempy/commit/b5f8363ccacd7c2efbbf1ee7d8b00dec81172caa))

- Do not run for pyproject.*
  ([`39a9aef`](https://github.com/fhempy/fhempy/commit/39a9aeff6b77b7c0bf17f43dc23ed323a6ff151c))

- Do tests after update manifest
  ([`a2c9a79`](https://github.com/fhempy/fhempy/commit/a2c9a79e959c4d0307b4dac94f4c994d2f607976))

- Fix checkout
  ([`ee7fd17`](https://github.com/fhempy/fhempy/commit/ee7fd1791038e9cb2dd9a5dd36466dfc8f1e684f))

- Fix dep updates
  ([`fa66b26`](https://github.com/fhempy/fhempy/commit/fa66b268497078de5eff9edaeef17a50f7c8cc8d))

- Fix loop
  ([`a30ab5d`](https://github.com/fhempy/fhempy/commit/a30ab5d1c2d06e1dc33aca4ea94c2618da207f63))

- Fix permission error
  ([`b8450b4`](https://github.com/fhempy/fhempy/commit/b8450b4487dc6f230423f2ad3a319687211a4ca4))

- Fix permissions
  ([`5400128`](https://github.com/fhempy/fhempy/commit/540012857e21d20a30980d95a835403e4e83e6b5))

- Fix permissions
  ([`3b0d59a`](https://github.com/fhempy/fhempy/commit/3b0d59a7e6c56fda70d7a428d81ba0923579af58))

- Further workflow changes
  ([`3d8e3cd`](https://github.com/fhempy/fhempy/commit/3d8e3cda5ad9981a40b5fac3b477211f283f22dd))

- Next try
  ([`5f96cd5`](https://github.com/fhempy/fhempy/commit/5f96cd592e966fbdd8a7a62029e09aca3e4bca31))

- Prevent duplicate checks
  ([`3385cb5`](https://github.com/fhempy/fhempy/commit/3385cb553212512cd9dae242fc01dc6685e2a148))

- Remove dep update
  ([`4f9171b`](https://github.com/fhempy/fhempy/commit/4f9171b00c3e51e2b53ad5734591af8e8293cf0d))

- Remove dependency update from tests.yml
  ([`c452ba7`](https://github.com/fhempy/fhempy/commit/c452ba7f9c86f46829c196343fd4bc55671bfcd6))

- Remove pycryptodome dependency as pycryptodomeex is used
  ([`d390692`](https://github.com/fhempy/fhempy/commit/d390692ea076e93de3b1955f272b5ff03133c9ee))

- Restructure for dep updates
  ([`ea97544`](https://github.com/fhempy/fhempy/commit/ea975448d06413f5cb601dd6b42c700ae2cd03eb))

- Run on manifest.json push
  ([`2d070eb`](https://github.com/fhempy/fhempy/commit/2d070ebc715ecf334c6eec8e33255bc5eaebd1b7))

- Run tests on every branch
  ([`072d092`](https://github.com/fhempy/fhempy/commit/072d09224712b46b924af1b44faaaaf49d8e6b24))

- Some yml updates
  ([`a80a31e`](https://github.com/fhempy/fhempy/commit/a80a31ebf0f508944b970f576e363a2eef8ff50a))

- Test pyproject2manifest on PRs
  ([`38ba28b`](https://github.com/fhempy/fhempy/commit/38ba28b55ca9dc53ef3a6a37c56f56bb3f9afc9d))

- Test update deps on PR
  ([`1ad66a4`](https://github.com/fhempy/fhempy/commit/1ad66a49e3da7393ada7a38e217a2f8be8ec6dff))

- Try reuseable workflow
  ([`ab3895f`](https://github.com/fhempy/fhempy/commit/ab3895f0a2e9bb5d95e749dcf512ba67a9bb1508))

- Update depencies
  ([`9336e19`](https://github.com/fhempy/fhempy/commit/9336e199a4870d0646e59e121f6ccbe6ef6ba3f7))

- Update dependencies
  ([`a3f8090`](https://github.com/fhempy/fhempy/commit/a3f80907097991cf24f7359ec88ec229d787f38b))

- Update manifest dependencies
  ([`d075bf5`](https://github.com/fhempy/fhempy/commit/d075bf5cb54333abda898082126d304a4bbe4ebd))

- Update meross-iot
  ([`5e31948`](https://github.com/fhempy/fhempy/commit/5e319481e712e015630e6ab154dc4983308d415e))

- Update mitemp-bt
  ([`ac82ea2`](https://github.com/fhempy/fhempy/commit/ac82ea2538411eefc930abc3be9f6faeec26d965))

- Update readme to include firmware pairing process
  ([#230](https://github.com/fhempy/fhempy/pull/230),
  [`445b5d8`](https://github.com/fhempy/fhempy/commit/445b5d8563a5a8d82b3d2353426b2c78cdb03097))

- **deps**: Bump importlib-metadata from 6.1.0 to 7.0.0
  ([#261](https://github.com/fhempy/fhempy/pull/261),
  [`67f517a`](https://github.com/fhempy/fhempy/commit/67f517a53b3f98029ea0b6507a5f2afd3e953447))

Bumps [importlib-metadata](https://github.com/python/importlib_metadata) from 6.1.0 to 7.0.0. -
  [Release notes](https://github.com/python/importlib_metadata/releases) -
  [Changelog](https://github.com/python/importlib_metadata/blob/main/NEWS.rst) -
  [Commits](https://github.com/python/importlib_metadata/compare/v6.1.0...v7.0.0)

--- updated-dependencies: - dependency-name: importlib-metadata dependency-type: direct:production

update-type: version-update:semver-major

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump pycryptodomex from 3.18.0 to 3.19.0
  ([#193](https://github.com/fhempy/fhempy/pull/193),
  [`22077f7`](https://github.com/fhempy/fhempy/commit/22077f75c45f54499c5c49d76884abc607caaad0))

* chore(deps): bump pycryptodomex from 3.18.0 to 3.19.0

Bumps [pycryptodomex](https://github.com/Legrandin/pycryptodome) from 3.18.0 to 3.19.0. - [Release
  notes](https://github.com/Legrandin/pycryptodome/releases) -
  [Changelog](https://github.com/Legrandin/pycryptodome/blob/master/Changelog.rst) -
  [Commits](https://github.com/Legrandin/pycryptodome/compare/v3.18.0...v3.19.0)

--- updated-dependencies: - dependency-name: pycryptodomex dependency-type: direct:production

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **deps**: Bump python-semantic-release/python-semantic-release
  ([#266](https://github.com/fhempy/fhempy/pull/266),
  [`ea016f0`](https://github.com/fhempy/fhempy/commit/ea016f0bb26b9a091a6014b2f36f9f9c9fa2b40f))

Bumps
  [python-semantic-release/python-semantic-release](https://github.com/python-semantic-release/python-semantic-release)
  from 8.5.1 to 8.7.0. - [Release
  notes](https://github.com/python-semantic-release/python-semantic-release/releases) -
  [Changelog](https://github.com/python-semantic-release/python-semantic-release/blob/master/CHANGELOG.md)
  -
  [Commits](https://github.com/python-semantic-release/python-semantic-release/compare/v8.5.1...v8.7.0)

--- updated-dependencies: - dependency-name: python-semantic-release/python-semantic-release
  dependency-type: direct:production

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump shogo82148/actions-setup-perl from 1.25.0 to 1.26.0
  ([#268](https://github.com/fhempy/fhempy/pull/268),
  [`629ff46`](https://github.com/fhempy/fhempy/commit/629ff463553a47c3f2501cf6e553026934eb2973))

--- updated-dependencies: - dependency-name: shogo82148/actions-setup-perl dependency-type:
  direct:production

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps-dev**: Bump asyncio-mqtt from 0.16.1 to 0.16.2
  ([#258](https://github.com/fhempy/fhempy/pull/258),
  [`04d25db`](https://github.com/fhempy/fhempy/commit/04d25db1c38095a4ef822c841cda0e8b0da4e2f6))

* chore(deps-dev): bump asyncio-mqtt from 0.16.1 to 0.16.2

Bumps [asyncio-mqtt](https://github.com/sbtinstruments/asyncio-mqtt) from 0.16.1 to 0.16.2. -
  [Release notes](https://github.com/sbtinstruments/asyncio-mqtt/releases) -
  [Changelog](https://github.com/sbtinstruments/aiomqtt/blob/main/CHANGELOG.md) -
  [Commits](https://github.com/sbtinstruments/asyncio-mqtt/commits)

--- updated-dependencies: - dependency-name: asyncio-mqtt dependency-type: direct:development

update-type: version-update:semver-patch

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **deps-dev**: Bump bluetooth-adapters from 0.15.2 to 0.16.2
  ([#260](https://github.com/fhempy/fhempy/pull/260),
  [`ab28f88`](https://github.com/fhempy/fhempy/commit/ab28f88e8b437b98188a41ce465390653d25d4c1))

* chore(deps-dev): bump bluetooth-adapters from 0.15.2 to 0.16.2

Bumps [bluetooth-adapters](https://github.com/bluetooth-devices/bluetooth-adapters) from 0.15.2 to
  0.16.2. - [Release notes](https://github.com/bluetooth-devices/bluetooth-adapters/releases) -
  [Changelog](https://github.com/Bluetooth-Devices/bluetooth-adapters/blob/main/CHANGELOG.md) -
  [Commits](https://github.com/bluetooth-devices/bluetooth-adapters/compare/v0.15.2...v0.16.2)

--- updated-dependencies: - dependency-name: bluetooth-adapters dependency-type: direct:development

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **deps-dev**: Bump goodwe from 0.2.27 to 0.2.33
  ([#267](https://github.com/fhempy/fhempy/pull/267),
  [`5ab6663`](https://github.com/fhempy/fhempy/commit/5ab66631ab878fb6e7c779ed1095c2e24bcee3a7))

* chore(deps-dev): bump goodwe from 0.2.27 to 0.2.33

Bumps [goodwe](https://github.com/marcelblijleven/goodwe) from 0.2.27 to 0.2.33. - [Release
  notes](https://github.com/marcelblijleven/goodwe/releases) -
  [Commits](https://github.com/marcelblijleven/goodwe/compare/v0.2.27...v0.2.33)

--- updated-dependencies: - dependency-name: goodwe dependency-type: direct:development

update-type: version-update:semver-patch

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **deps-dev**: Bump meross-iot from 0.4.5.7 to 0.4.6.0
  ([#255](https://github.com/fhempy/fhempy/pull/255),
  [`7dad408`](https://github.com/fhempy/fhempy/commit/7dad408fa443050e4244d892a8256f82160b5f9a))

- **deps-dev**: Bump mitemp-bt from 0.0.3 to 0.0.5
  ([#254](https://github.com/fhempy/fhempy/pull/254),
  [`630dc87`](https://github.com/fhempy/fhempy/commit/630dc8771106a3a82a79af60ff20c9881f73716d))

- **deps-dev**: Bump pychromecast from 13.0.7 to 13.0.8
  ([#259](https://github.com/fhempy/fhempy/pull/259),
  [`ed6c319`](https://github.com/fhempy/fhempy/commit/ed6c319150db498fb8e2935a9e3b83d0dfa3ddf3))

* chore(deps-dev): bump pychromecast from 13.0.7 to 13.0.8

Bumps [pychromecast](https://github.com/balloob/pychromecast) from 13.0.7 to 13.0.8. - [Release
  notes](https://github.com/balloob/pychromecast/releases) -
  [Commits](https://github.com/balloob/pychromecast/compare/13.0.7...13.0.8)

--- updated-dependencies: - dependency-name: pychromecast dependency-type: direct:development

update-type: version-update:semver-patch

...

Signed-off-by: dependabot[bot] <support@github.com>

* action: auto update manifest.json

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

---------

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

- **deps-dev**: Bump pytest-asyncio from 0.21.1 to 0.23.2
  ([#249](https://github.com/fhempy/fhempy/pull/249),
  [`5c6c7d8`](https://github.com/fhempy/fhempy/commit/5c6c7d8808fef1dfa7400520254f96b8f2325eec))

### Features

- **tibber**: Add tibber module ([#222](https://github.com/fhempy/fhempy/pull/222),
  [`7d89477`](https://github.com/fhempy/fhempy/commit/7d89477237d98fd479059b6e7290733fbfdf4f39))


## v0.1.690 (2023-12-19)

### Chores

- Cleanup manifest files
  ([`ca31810`](https://github.com/fhempy/fhempy/commit/ca3181052f6ca27f2a301d6b298134459f5781ff))

- Cleanup manifest files
  ([`5926ded`](https://github.com/fhempy/fhempy/commit/5926ded39aeea0ebe6e4dfd98b5319971002d204))

- Cleanup manifest files
  ([`068640e`](https://github.com/fhempy/fhempy/commit/068640e552b5bc4d973f3cd5adea5266b38cdd06))

- Remove schedule time from dependabot
  ([`aa09be4`](https://github.com/fhempy/fhempy/commit/aa09be45e155e58e6978854233f311571d7caeca))

- Resolve dependencies
  ([`4e44df7`](https://github.com/fhempy/fhempy/commit/4e44df73158a7ce6b3e74af70dafded0157ccf0b))

- Run dependabot daily
  ([`0d6bc27`](https://github.com/fhempy/fhempy/commit/0d6bc27ba5037600fb03e296b1b48cc1b2cf74d3))

- Try to handle libraries with dependabot
  ([`f6c379d`](https://github.com/fhempy/fhempy/commit/f6c379d0889931b30d6e91fbd99fd8250befe06d))

- Update dependencies lock file
  ([`1af3235`](https://github.com/fhempy/fhempy/commit/1af32354c17894ad37391ec4ef2f4fcf9e8cbe09))

- Update manifest files
  ([`fb7ab3e`](https://github.com/fhempy/fhempy/commit/fb7ab3e435e0e497ee9f3b4ae92749ca914d467c))

- Update spotipy
  ([`a90ac1e`](https://github.com/fhempy/fhempy/commit/a90ac1e56348e412c6fcc7a2f16aff14a0eb16a6))

- Update spotipy and paho-mqtt
  ([`4bea873`](https://github.com/fhempy/fhempy/commit/4bea8734df5d8eadf56f8fb20c483e69b237b3ab))

- **deps**: Bump aiohttp from 3.9.0 to 3.9.1 ([#250](https://github.com/fhempy/fhempy/pull/250),
  [`c0f5bce`](https://github.com/fhempy/fhempy/commit/c0f5bcefb6e9a92e23766e01684d9b5be9c4f34f))

Bumps [aiohttp](https://github.com/aio-libs/aiohttp) from 3.9.0 to 3.9.1. - [Release
  notes](https://github.com/aio-libs/aiohttp/releases) -
  [Changelog](https://github.com/aio-libs/aiohttp/blob/master/CHANGES.rst) -
  [Commits](https://github.com/aio-libs/aiohttp/compare/v3.9.0...v3.9.1)

--- updated-dependencies: - dependency-name: aiohttp dependency-type: direct:production

update-type: version-update:semver-patch

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump async-upnp-client from 0.31.2 to 0.38.0
  ([#256](https://github.com/fhempy/fhempy/pull/256),
  [`16d63fe`](https://github.com/fhempy/fhempy/commit/16d63fee9d09a89a134a7b94cdd24b2e83ebd3d1))

Bumps [async-upnp-client](https://github.com/StevenLooman/async_upnp_client) from 0.31.2 to 0.38.0.
  - [Changelog](https://github.com/StevenLooman/async_upnp_client/blob/development/CHANGES.rst) -
  [Commits](https://github.com/StevenLooman/async_upnp_client/compare/0.31.2...0.38.0)

--- updated-dependencies: - dependency-name: async-upnp-client dependency-type: direct:production

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump markdown2 from 2.4.10 to 2.4.12 ([#251](https://github.com/fhempy/fhempy/pull/251),
  [`ede5e10`](https://github.com/fhempy/fhempy/commit/ede5e104fbbd52276b6ecb2a930e13b10356853f))

Bumps [markdown2](https://github.com/trentm/python-markdown2) from 2.4.10 to 2.4.12. -
  [Changelog](https://github.com/trentm/python-markdown2/blob/master/CHANGES.md) -
  [Commits](https://github.com/trentm/python-markdown2/compare/2.4.10...2.4.12)

--- updated-dependencies: - dependency-name: markdown2 dependency-type: direct:production

update-type: version-update:semver-patch

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump python-semantic-release/python-semantic-release
  ([#252](https://github.com/fhempy/fhempy/pull/252),
  [`c3fc8d9`](https://github.com/fhempy/fhempy/commit/c3fc8d9eae54e42ca8fa5372febb756fe2b75355))

Bumps
  [python-semantic-release/python-semantic-release](https://github.com/python-semantic-release/python-semantic-release)
  from 8.3.0 to 8.5.1. - [Release
  notes](https://github.com/python-semantic-release/python-semantic-release/releases) -
  [Changelog](https://github.com/python-semantic-release/python-semantic-release/blob/master/CHANGELOG.md)
  -
  [Commits](https://github.com/python-semantic-release/python-semantic-release/compare/v8.3.0...v8.5.1)

--- updated-dependencies: - dependency-name: python-semantic-release/python-semantic-release
  dependency-type: direct:production

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>


## v0.1.689 (2023-12-17)

### Bug Fixes

- **fhempy**: Check for venv activate command
  ([`3539c66`](https://github.com/fhempy/fhempy/commit/3539c66094954b8e00433d76526e3c1066e57b2d))

- **skodaconnect**: Update lib
  ([`79eca38`](https://github.com/fhempy/fhempy/commit/79eca38c3567c2e816642190c01e5850454b9353))

### Chores

- Inform about venv requirement
  ([`e7c18d2`](https://github.com/fhempy/fhempy/commit/e7c18d287cb2901370e155ef08e2de1db5df7a0d))

- Missing new line
  ([`43fee61`](https://github.com/fhempy/fhempy/commit/43fee610b83e22c3caa403cb9f4e6d59083e6117))


## v0.1.688 (2023-12-17)


## v0.1.687 (2023-12-17)

### Chores

- Add gh-actions and test some module manifest.json files
  ([`4f6e6a6`](https://github.com/fhempy/fhempy/commit/4f6e6a691b0d08e7965017c6673917f6f30ebe5e))

- **deps**: Bump actions/checkout from 3 to 4 ([#243](https://github.com/fhempy/fhempy/pull/243),
  [`dc167a2`](https://github.com/fhempy/fhempy/commit/dc167a201e5425b00f3e291c1dfa9fcc6019c621))

- **deps**: Bump actions/setup-python from 4 to 5
  ([#244](https://github.com/fhempy/fhempy/pull/244),
  [`9a26482`](https://github.com/fhempy/fhempy/commit/9a2648223c65b0f0db36c6d34fdb8821f5356ed9))

- **deps**: Bump actions/stale from 3 to 9 ([#238](https://github.com/fhempy/fhempy/pull/238),
  [`b09ad38`](https://github.com/fhempy/fhempy/commit/b09ad38cfb1d8e7ab44b7831524fe0ed6739db06))

- **deps**: Bump fhem/fhem-controls-actions from 2.2.0 to 2.2.1
  ([#242](https://github.com/fhempy/fhempy/pull/242),
  [`af9a2c1`](https://github.com/fhempy/fhempy/commit/af9a2c17d041c0c99a62875af4ba828d9414d5a9))

- **deps**: Bump shogo82148/actions-setup-perl from 1.18.0 to 1.25.0
  ([#240](https://github.com/fhempy/fhempy/pull/240),
  [`4aac589`](https://github.com/fhempy/fhempy/commit/4aac5897bd197a23a2304a21581e8fc044b56c45))

- **deps**: Bump websockets from 11.0.3 to 12.0 ([#247](https://github.com/fhempy/fhempy/pull/247),
  [`23d0f0a`](https://github.com/fhempy/fhempy/commit/23d0f0a09d29936fa0eeb06b6d5438728df64001))

Bumps [websockets](https://github.com/python-websockets/websockets) from 11.0.3 to 12.0. - [Release
  notes](https://github.com/python-websockets/websockets/releases) -
  [Commits](https://github.com/python-websockets/websockets/compare/11.0.3...12.0)

--- updated-dependencies: - dependency-name: websockets dependency-type: direct:production

update-type: version-update:semver-major

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump zeroconf from 0.129.0 to 0.130.0
  ([#245](https://github.com/fhempy/fhempy/pull/245),
  [`809890e`](https://github.com/fhempy/fhempy/commit/809890ea59196047843291be1c1c785e655af6ad))

Bumps [zeroconf](https://github.com/python-zeroconf/python-zeroconf) from 0.129.0 to 0.130.0. -
  [Release notes](https://github.com/python-zeroconf/python-zeroconf/releases) -
  [Changelog](https://github.com/python-zeroconf/python-zeroconf/blob/master/CHANGELOG.md) -
  [Commits](https://github.com/python-zeroconf/python-zeroconf/compare/0.129.0...0.130.0)

--- updated-dependencies: - dependency-name: zeroconf dependency-type: direct:production

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump zeroconf from 0.64.1 to 0.129.0 ([#237](https://github.com/fhempy/fhempy/pull/237),
  [`d0d052e`](https://github.com/fhempy/fhempy/commit/d0d052e22a57019d8e251d3848dec90b9f4bac5e))

Bumps [zeroconf](https://github.com/python-zeroconf/python-zeroconf) from 0.64.1 to 0.129.0. -
  [Release notes](https://github.com/python-zeroconf/python-zeroconf/releases) -
  [Changelog](https://github.com/python-zeroconf/python-zeroconf/blob/master/CHANGELOG.md) -
  [Commits](https://github.com/python-zeroconf/python-zeroconf/compare/0.64.1...0.129.0)

--- updated-dependencies: - dependency-name: zeroconf dependency-type: direct:production

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps-dev**: Bump pytest from 7.4.2 to 7.4.3 ([#239](https://github.com/fhempy/fhempy/pull/239),
  [`6a08efb`](https://github.com/fhempy/fhempy/commit/6a08efbd464c06bc1392d97cceff52a9be947dd0))

- **deps-dev**: Bump pytest-env from 1.0.1 to 1.1.3
  ([#246](https://github.com/fhempy/fhempy/pull/246),
  [`24ba5fe`](https://github.com/fhempy/fhempy/commit/24ba5fefab1e0fe95d261d4e962d657af87ac72c))

- **deps-dev**: Bump tox from 4.11.3 to 4.11.4 ([#241](https://github.com/fhempy/fhempy/pull/241),
  [`d21ec28`](https://github.com/fhempy/fhempy/commit/d21ec2833129c5102ae8cc7002c90fd18080997b))


## v0.1.686 (2023-12-16)

### Bug Fixes

- **prusalink**: Requires python 3.10 or higher
  ([`3082abd`](https://github.com/fhempy/fhempy/commit/3082abdeed0590c2ee9e4939b7ebf05f811a5c57))

### Chores

- Test only with python 3.10 and 3.11
  ([`e5a5fad`](https://github.com/fhempy/fhempy/commit/e5a5fad9cd49b12a19404d24a06e6c42538c1559))

- **deps**: Bump aiohttp from 3.8.6 to 3.9.0 ([#236](https://github.com/fhempy/fhempy/pull/236),
  [`1a18d6a`](https://github.com/fhempy/fhempy/commit/1a18d6a81a0189457269a9752f9ec0bf4042d893))

Bumps [aiohttp](https://github.com/aio-libs/aiohttp) from 3.8.6 to 3.9.0. - [Release
  notes](https://github.com/aio-libs/aiohttp/releases) -
  [Changelog](https://github.com/aio-libs/aiohttp/blob/master/CHANGES.rst) -
  [Commits](https://github.com/aio-libs/aiohttp/compare/v3.8.6...v3.9.0)

--- updated-dependencies: - dependency-name: aiohttp dependency-type: direct:production

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump urllib3 from 2.0.6 to 2.0.7 ([#208](https://github.com/fhempy/fhempy/pull/208),
  [`6376ba5`](https://github.com/fhempy/fhempy/commit/6376ba537d19bbb02b28a4b52bb5b4d5f1454eb1))

Bumps [urllib3](https://github.com/urllib3/urllib3) from 2.0.6 to 2.0.7. - [Release
  notes](https://github.com/urllib3/urllib3/releases) -
  [Changelog](https://github.com/urllib3/urllib3/blob/main/CHANGES.rst) -
  [Commits](https://github.com/urllib3/urllib3/compare/2.0.6...2.0.7)

--- updated-dependencies: - dependency-name: urllib3 dependency-type: indirect

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

### Features

- **prusalink**: Support prusa 3d printer via prusalink
  ([`6dcea09`](https://github.com/fhempy/fhempy/commit/6dcea093848823f4e1163ad93168bee7cca786db))


## v0.1.685 (2023-12-16)

### Bug Fixes

- **bt_presence**: Update bt_proximity
  ([`8a34a11`](https://github.com/fhempy/fhempy/commit/8a34a11677e1cdf7dcda3833575faf9ed782764a))

- **bt_presence**: Use pybluez from git
  ([`7639626`](https://github.com/fhempy/fhempy/commit/7639626c3b92f194a4f23a99acca7a1a8db96a05))

- **bt_presence**: Use pybluez2 instead of pybluez
  ([`8f5717d`](https://github.com/fhempy/fhempy/commit/8f5717da66b6fc9a5e396791f7622296d9114829))

- **fhempy**: Add check if venv creation was successful
  ([`dd065e5`](https://github.com/fhempy/fhempy/commit/dd065e58bd90c64deff57a73ef8945c7de404eb4))

- **fhempy**: Add venv creation
  ([`f296a39`](https://github.com/fhempy/fhempy/commit/f296a396cef7d67a350f5f0a0901eb4545f6cb27))

- **fhempy**: Do not create venv in container environment
  ([#218](https://github.com/fhempy/fhempy/pull/218),
  [`98ebf9e`](https://github.com/fhempy/fhempy/commit/98ebf9ec5ca9698667d294caeb466b061978e0e1))

- **fhempy**: Do venv check only for non-container envs
  ([#218](https://github.com/fhempy/fhempy/pull/218),
  [`526b92a`](https://github.com/fhempy/fhempy/commit/526b92a339d89c43419deef5432b39aa7ab774b4))

- **fhempy**: Fix Line52 in fhempy ([#234](https://github.com/fhempy/fhempy/pull/234),
  [`24e47a8`](https://github.com/fhempy/fhempy/commit/24e47a84ff9e0610656bdea53c2270482de32b02))

* Modify default poll intervall to 300 seconds

* - Fix Line52 in fhempy - Update BaseLib Ring

- **fhempy**: Install fhempy in venv
  ([`2f05060`](https://github.com/fhempy/fhempy/commit/2f05060c022b12101badc9227cc240e16896656c))

- **object_detection**: Update libs
  ([`d6618b8`](https://github.com/fhempy/fhempy/commit/d6618b8546a116e8322b0d710e99674adaa32f2d))


## v0.1.684 (2023-12-12)

### Bug Fixes

- **fhempy**: Do not report error if .fhempy dir exists already
  ([`4c7c901`](https://github.com/fhempy/fhempy/commit/4c7c9018d331294ca36836ec8a7dd78272af9d6a))

- **googlecast**: Add six dependency
  ([`aa79813`](https://github.com/fhempy/fhempy/commit/aa79813e5011a3366c166a1dfd5f6d54f8612edf))

- **miio**: Add six dependency
  ([`aef754b`](https://github.com/fhempy/fhempy/commit/aef754b9688ebaba40e836d624772ed07a4f4388))


## v0.1.683 (2023-12-12)

### Bug Fixes

- **fhempy**: Create venv for fhempy installations to support bookworm
  ([#218](https://github.com/fhempy/fhempy/pull/218),
  [`9d5f9b7`](https://github.com/fhempy/fhempy/commit/9d5f9b758afdf05bd69621718b845dd7a7e4225a))

### Features

- **fhempy**: Add error log if another fhempy instance is running already
  ([`4a42883`](https://github.com/fhempy/fhempy/commit/4a42883c7ccf4b764417765b3a8c1bac6c12f9cc))


## v0.1.682 (2023-12-05)

### Bug Fixes

- **esphome**: Update lib to 2023.11.6
  ([`b20339a`](https://github.com/fhempy/fhempy/commit/b20339a0ff8d2e570b032cc04595f88a574c32bf))

- **ring**: Fix tests
  ([`0e7272f`](https://github.com/fhempy/fhempy/commit/0e7272fb299aaaabf9faf06135ca3a56bd7f1ec6))

- **xiaomi_gateway3**: Update python-miio to 0.5.12
  ([`9b2782f`](https://github.com/fhempy/fhempy/commit/9b2782f7631f7b6883d4b1eb9c3b447d03fbf994))

- **xiaomi_gateway3**: Update python-miio to 0.5.12
  ([`fcec43d`](https://github.com/fhempy/fhempy/commit/fcec43d085a57d83cc101e650990f568400b79b3))


## v0.1.681 (2023-11-18)

### Bug Fixes

- **fhempy**: Add missing packaging dep
  ([`4ca2884`](https://github.com/fhempy/fhempy/commit/4ca2884936070fcc866800743d5ba2e9198a21f9))

- **meross**: Add setuptools requirement
  ([`587fef9`](https://github.com/fhempy/fhempy/commit/587fef9757113f2eecd67858320d549e27eb457f))

- **miflora**: Add setuptools requirement
  ([`20999c9`](https://github.com/fhempy/fhempy/commit/20999c9b7e3efbdd5c28b819bac737ba3ef39c73))


## v0.1.680 (2023-11-18)

### Bug Fixes

- **fhempy**: Remove deprecated pkg_resources
  ([`a766fb7`](https://github.com/fhempy/fhempy/commit/a766fb7489dd26fbe7fc78db85eb8e90c6e4ad3c))

- **fusionsolar**: Try to fix local time issue ([#215](https://github.com/fhempy/fhempy/pull/215),
  [`668e440`](https://github.com/fhempy/fhempy/commit/668e4407dfb9a75a63f50d8cfa7f49e3857bd555))

- **fusionsolar**: Try to fix local time issue ([#219](https://github.com/fhempy/fhempy/pull/219),
  [`0b9d387`](https://github.com/fhempy/fhempy/commit/0b9d387c4bca526c58c33e527bf148078c582697))

### Chores

- Remove fhempy.sh
  ([`4d81501`](https://github.com/fhempy/fhempy/commit/4d815019ae60d3fafb3cfacf0702d0a1feef2a40))


## v0.1.679 (2023-11-18)

### Chores

- Fix python-semantic-release 8.3.0
  ([`7c321e1`](https://github.com/fhempy/fhempy/commit/7c321e1719ec93b6871666e6fee78ddedce9ecdc))

- Use python-semantic-release 8.3.0
  ([`43d098c`](https://github.com/fhempy/fhempy/commit/43d098ce11cf1815ab05efee459b6a2bb93f0069))


## v0.1.678 (2023-11-18)

### Features

- **pyit600**: Reading for hvac_action added ([#224](https://github.com/fhempy/fhempy/pull/224),
  [`d35d303`](https://github.com/fhempy/fhempy/commit/d35d3031aa789f590d949fa8c023f28b1d382af6))

* minor fixes

* usage description updated

* retry after connection timeout added

* fix: missing break added

* additional attributes added

* reading for hvac_action added


## v0.1.677 (2023-11-17)

### Bug Fixes

- **skodaconnect**: Modify default poll intervall to 300 seconds
  ([#221](https://github.com/fhempy/fhempy/pull/221),
  [`629940c`](https://github.com/fhempy/fhempy/commit/629940c5da5e1b17b9666bc86f85a1666c4db14e))

### Features

- **rct_power**: Adding options for manual grid loading
  ([#223](https://github.com/fhempy/fhempy/pull/223),
  [`58bdec5`](https://github.com/fhempy/fhempy/commit/58bdec560e5c064d66e71c98463e8f1dc9ec0568))

https://github.com/weltenwort/home-assistant-rct-power-integration/discussions/277


## v0.1.676 (2023-11-12)

### Bug Fixes

- **fusionsolar**: Fix multiregion account again
  ([`25eef13`](https://github.com/fhempy/fhempy/commit/25eef13ca3712b3406e531589082de2339effcb2))


## v0.1.675 (2023-11-12)

### Bug Fixes

- **fusionsolar**: Fix multiregion accounts
  ([`256e464`](https://github.com/fhempy/fhempy/commit/256e464d135f88f7304a1f80e52a338b0b99cd09))


## v0.1.674 (2023-11-11)

### Bug Fixes

- **huawei_modbus**: Add Python 3.10 or higher requirement
  ([`04b72c9`](https://github.com/fhempy/fhempy/commit/04b72c9ddb8300ef0f7bd9961e6c15e550a8cb0f))

### Features

- **fusionsolar**: Support multiregion accounts
  ([`293b209`](https://github.com/fhempy/fhempy/commit/293b2091d3bc58e9d102d32cc6b85e4dcb112177))


## v0.1.673 (2023-11-10)

### Bug Fixes

- **huawei_modbus**: Moved import to ensure event loop running
  ([`ada2d4f`](https://github.com/fhempy/fhempy/commit/ada2d4f10af2ebdf6632e0e8998c60f56d47a724))


## v0.1.672 (2023-11-10)

### Chores

- Add quick & dirty development instructions
  ([`f3e7d18`](https://github.com/fhempy/fhempy/commit/f3e7d18d3b180283c27273df9d61daaf4403243b))

- Update fhem-controls-actions
  ([`4fd76af`](https://github.com/fhempy/fhempy/commit/4fd76afd760f9ca007122ec8c5b1d997e120933b))

### Features

- **huawei_modbus**: Add Huawei ModBus module
  ([`28abee1`](https://github.com/fhempy/fhempy/commit/28abee157e7a09fa4389a83b314f5df3c46168ac))


## v0.1.671 (2023-11-10)

### Bug Fixes

- **fhempy**: Add dev dependencies, min version python 3.8
  ([`fcde943`](https://github.com/fhempy/fhempy/commit/fcde9432ae87377dab1fcfdd67ab3a21b7078e2e))

- **fhempy**: Use poetry for tox
  ([`c579343`](https://github.com/fhempy/fhempy/commit/c579343200c340afb7f98b33f28d41451971d63b))

- **ring**: Ring Doorbell - Update BaseLib ([#213](https://github.com/fhempy/fhempy/pull/213),
  [`c59b3e4`](https://github.com/fhempy/fhempy/commit/c59b3e4485c2cd19e19ef12ce6afbf8920fe59fa))

* Update BaseLibs SkodaConnect and Ring

* Ring Doorbell - Update BaseLib

* Important Update in BaseLib. Versions <1.3.8 not working anymore

* Ring Update to latest BaseLib

---------

Co-authored-by: Dominik <dominik.karall@gmail.com>

- **skodaconnect**: Update base lib ([#217](https://github.com/fhempy/fhempy/pull/217),
  [`2de2114`](https://github.com/fhempy/fhempy/commit/2de211469867eceaf10d357e94657dbc96d1257b))

Bump skodaconnect to 1.3.8

This Version is needed: "Updated User-Agent in order to get code on par with recent Android and IOS
  apps.

Outdated User-Agent from older app version seems to be blocked now at token endpoints. This change
  is confirmed working with Enyaq owners."

### Chores

- Install poetry
  ([`96b8610`](https://github.com/fhempy/fhempy/commit/96b861069e9a4b9bf4805aede5ab5a8e677974ff))


## v0.1.670 (2023-10-08)

### Bug Fixes

- **googlecast**: Try to fix spotify playback ([#196](https://github.com/fhempy/fhempy/pull/196),
  [`30eea09`](https://github.com/fhempy/fhempy/commit/30eea09b1a64a2b31db4aca164423c720d6b8672))

### Continuous Integration

- Move release.sh functionality to github actions
  ([`2661fa1`](https://github.com/fhempy/fhempy/commit/2661fa10f7afcbcaaca13110906cb6a19dcee371))


## v0.1.669 (2023-10-08)

### Chores

- Fix versioning
  ([`a99193e`](https://github.com/fhempy/fhempy/commit/a99193e35e8cda66edd174ebb9070962758e58c6))


## v0.1.668 (2023-10-08)

### Chores

- Update release.yml
  ([`9704eee`](https://github.com/fhempy/fhempy/commit/9704eee16a68e2e19f6bb281e6b340bd13126154))


## v0.1.667 (2023-10-08)


## v0.1.666 (2023-10-08)

### Bug Fixes

- **googlecast**: Update libraries ([#202](https://github.com/fhempy/fhempy/pull/202),
  [`db5b444`](https://github.com/fhempy/fhempy/commit/db5b4449bb44eced89a45542262391f8298bccd9))

### Chores

- Add semantic_release with poetry
  ([`3068664`](https://github.com/fhempy/fhempy/commit/30686640aac50274d30c85c920e846e12770ac7f))

- Auto update controls
  ([`e72edde`](https://github.com/fhempy/fhempy/commit/e72edde61dfee0298d8e43945e71008a0430f7dd))

- Auto update controls
  ([`0fdc06c`](https://github.com/fhempy/fhempy/commit/0fdc06c8a2d2b152e2be1a1accca22b16e8f54c2))

- Fix build with pyproject.toml
  ([`a16f7ee`](https://github.com/fhempy/fhempy/commit/a16f7ee9667e852498266e4fa4ac1289401587f4))

- Fix semantic_release build
  ([`8e54690`](https://github.com/fhempy/fhempy/commit/8e5469067c1f063e9a34b0319f2ac4048d66aaa0))

- Test gh actions release
  ([`37698a9`](https://github.com/fhempy/fhempy/commit/37698a984d7c810c68e424f69802753f3ff0aad8))

- Try to fix build
  ([`62b069c`](https://github.com/fhempy/fhempy/commit/62b069cd4e843c6219b2cab6ace23af7c79dd459))

- Try to fix checkout permissions
  ([`d04c963`](https://github.com/fhempy/fhempy/commit/d04c96310d0b5aeb56e28f63cb010c695ae81d50))

- Try to fix commit
  ([`ac8c329`](https://github.com/fhempy/fhempy/commit/ac8c329d1be5b3d7e2449a439a495bfcceb78f19))

- Try to fix perl setup
  ([`957a9cf`](https://github.com/fhempy/fhempy/commit/957a9cfbf3be71ac11d700668297e45a28b97f36))

- Try to use pyproject.toml
  ([`5abc23a`](https://github.com/fhempy/fhempy/commit/5abc23a472d0282194999a6b0ae92ffd1b926e5d))

- Update release.yml
  ([`e0bb41e`](https://github.com/fhempy/fhempy/commit/e0bb41e91ed469781deefd150a93278291bce422))

- Update release.yml
  ([`951ef9a`](https://github.com/fhempy/fhempy/commit/951ef9a819401335d86b305c5f8054ead64b7054))

- Update release.yml
  ([`799bbd7`](https://github.com/fhempy/fhempy/commit/799bbd7ae7cdf0c08f5f02667e907d0f0c0a008b))

- Update release.yml
  ([`d906c87`](https://github.com/fhempy/fhempy/commit/d906c8729c93ac98af7e16685babc64a6fb489c0))

- Update release.yml
  ([`c15db54`](https://github.com/fhempy/fhempy/commit/c15db5433ea31fdb741c981c230dd7e0f62a79f9))

- Update release.yml
  ([`a692907`](https://github.com/fhempy/fhempy/commit/a692907dd49fe65574d190e9fffe1b3553c098a3))

- Update release.yml
  ([`7b56ab4`](https://github.com/fhempy/fhempy/commit/7b56ab498a57a806d06526bbeac4779202b24bdb))

- Update release.yml
  ([`15b861b`](https://github.com/fhempy/fhempy/commit/15b861bb128e94e88c19a67b1ad95a6f8a3116a4))

- Use poetry
  ([`a0e2385`](https://github.com/fhempy/fhempy/commit/a0e238573bf1c44dd59532ef8485f295827eb3ed))

- Use poetry
  ([`9fdbbef`](https://github.com/fhempy/fhempy/commit/9fdbbef1d84e5ab43a9512afda8205827eb5746a))


## v0.1.665 (2023-09-09)

### Bug Fixes

- **object_detection**: Support python 3.10
  ([`62e0183`](https://github.com/fhempy/fhempy/commit/62e0183694dbe68f57ee082ee8cf6fc5c9c6c306))


## v0.1.664 (2023-09-09)

### Bug Fixes

- **skodaconnect**: Fix possible installation issues
  ([`fb360d3`](https://github.com/fhempy/fhempy/commit/fb360d3d2be591d51b9cd79c9ee29acca9bb8ed0))


## v0.1.663 (2023-09-09)

### Bug Fixes

- **homekit**: Update aiohomekit lib
  ([`fb5c4fc`](https://github.com/fhempy/fhempy/commit/fb5c4fccd88ea1cc48a7913bad46b454083aead0))

- **skodaconnect**: Fix installation dependency
  ([`b78ec37`](https://github.com/fhempy/fhempy/commit/b78ec375a41244ad70f88bdf69857a08179fbaab))

### Chores

- Add test for python 3.10
  ([`ab8e2a0`](https://github.com/fhempy/fhempy/commit/ab8e2a01ac86343a4b5f31a02160bd3fd64b2ebf))


## v0.1.662 (2023-09-09)

### Bug Fixes

- **seatconnect**: Update seatconnect lib ([#190](https://github.com/fhempy/fhempy/pull/190),
  [`d2ae3ef`](https://github.com/fhempy/fhempy/commit/d2ae3ef34cc36119027ac1847e43715c28bb07e4))


## v0.1.661 (2023-08-16)

### Chores

- **deps**: Bump aiohttp[speedups] from 3.8.4 to 3.8.5
  ([#175](https://github.com/fhempy/fhempy/pull/175),
  [`43e684c`](https://github.com/fhempy/fhempy/commit/43e684c3ceff1c6caa220608406419a0933753c5))

Bumps [aiohttp[speedups]](https://github.com/aio-libs/aiohttp) from 3.8.4 to 3.8.5. - [Release
  notes](https://github.com/aio-libs/aiohttp/releases) -
  [Changelog](https://github.com/aio-libs/aiohttp/blob/v3.8.5/CHANGES.rst) -
  [Commits](https://github.com/aio-libs/aiohttp/compare/v3.8.4...v3.8.5)

--- updated-dependencies: - dependency-name: aiohttp[speedups] dependency-type: direct:production

update-type: version-update:semver-patch

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump markdown2 from 2.4.8 to 2.4.10 ([#177](https://github.com/fhempy/fhempy/pull/177),
  [`884e47a`](https://github.com/fhempy/fhempy/commit/884e47a59bfdc0378835411aae91b13b0ffe9694))

Bumps [markdown2](https://github.com/trentm/python-markdown2) from 2.4.8 to 2.4.10. -
  [Changelog](https://github.com/trentm/python-markdown2/blob/master/CHANGES.md) -
  [Commits](https://github.com/trentm/python-markdown2/compare/2.4.8...2.4.10)

--- updated-dependencies: - dependency-name: markdown2 dependency-type: direct:production

update-type: version-update:semver-patch

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

### Features

- **skodaconnect**: Add some features ([#180](https://github.com/fhempy/fhempy/pull/180),
  [`4662110`](https://github.com/fhempy/fhempy/commit/46621102f7bd0b13bad19f99e33a24bb05b5562c))

- added setting for EV Cars - added "connected" state - added int-cast to charge_limit


## v0.1.660 (2023-07-10)

### Bug Fixes

- **fhempy**: Add async upnp client to requirements
  ([`bbb68f5`](https://github.com/fhempy/fhempy/commit/bbb68f5f8dcc33eed0e2f5f3af16a67cc6eea097))


## v0.1.659 (2023-07-10)

### Bug Fixes

- **kia_hyundai**: Update base lib to 3.3.12
  ([`8f4b732`](https://github.com/fhempy/fhempy/commit/8f4b73289750ac647b570b45c40d6bc8ac2603fb))

- **seatconnect**: Update base lib to 1.1.7 ([#168](https://github.com/fhempy/fhempy/pull/168),
  [`72acd0d`](https://github.com/fhempy/fhempy/commit/72acd0d5f316b9a577ec13b7ca0e3a751388661d))

- **skodaconnect**: Update base lib to 1.3.6
  ([`34460fc`](https://github.com/fhempy/fhempy/commit/34460fc55cf2e32d75f675ecf931ac39fcbdbec5))

- **tuya**: Fix energy calculation
  ([`aa9a52b`](https://github.com/fhempy/fhempy/commit/aa9a52b818937e075e9cc0c32c65414c105dccfc))


## v0.1.658 (2023-06-17)

### Bug Fixes

- **tuya**: Fix localkey attr on create_device ([#162](https://github.com/fhempy/fhempy/pull/162),
  [`b45555d`](https://github.com/fhempy/fhempy/commit/b45555d6d74c44dd98b52868f38ee5bf75ec66b4))


## v0.1.657 (2023-06-17)

### Bug Fixes

- **fhempy**: Add pyOpenSSL for cryptography
  ([`9494bc4`](https://github.com/fhempy/fhempy/commit/9494bc49844311ae5c488ee16c61c048b94f9cf1))

- **fhempy**: Add pyOpenSSL for cryptography
  ([`1dc4a78`](https://github.com/fhempy/fhempy/commit/1dc4a78d76082b199502fc08548ccf140a1da69e))

- **homekit**: Do set call async
  ([`b5fd2eb`](https://github.com/fhempy/fhempy/commit/b5fd2ebbc51f3864703397b3e0c7bb11211108e5))

- **homekit**: Do set call async
  ([`9e0821e`](https://github.com/fhempy/fhempy/commit/9e0821ed4df01608abb5826a909de05ab98a0a7f))


## v0.1.656 (2023-06-11)

### Bug Fixes

- **fhempy**: Fix cryptography imports
  ([`3eddf85`](https://github.com/fhempy/fhempy/commit/3eddf853ef9571b0ebee49250ffd8e826f20ce7b))


## v0.1.655 (2023-06-11)

### Bug Fixes

- **homekit**: Fix cryptography version
  ([`2d66139`](https://github.com/fhempy/fhempy/commit/2d661398dc99d035a91b5e2738b56df21cfa8c69))


## v0.1.654 (2023-06-11)

### Chores

- Update controls
  ([`83b0ae1`](https://github.com/fhempy/fhempy/commit/83b0ae1454cea1ae16bb76dd3111d1f543476d70))

### Features

- **fhempy**: Update zeroconf
  ([`509cddd`](https://github.com/fhempy/fhempy/commit/509cdddd865d56a150d62dfd12d2101b94fd4c77))


## v0.1.653 (2023-06-11)

### Features

- **homekit**: Initial version of homekit support (very basic!)
  ([`4171521`](https://github.com/fhempy/fhempy/commit/4171521e34b6b712e1330e7e41abda3cbbe9de99))


## v0.1.652 (2023-06-05)

### Bug Fixes

- **tuya**: Fix localkey attr on create
  ([`e697616`](https://github.com/fhempy/fhempy/commit/e697616aae47973b3655da1ed74e05d73c5b2160))

- **tuya**: Fix localkey attr on create
  ([`e8d620a`](https://github.com/fhempy/fhempy/commit/e8d620af06119ed421a7c42453eb35ee6ff458ae))


## v0.1.651 (2023-05-27)

### Bug Fixes

- **seatconnect**: Use cryptography 3.3.2
  ([`3e7f943`](https://github.com/fhempy/fhempy/commit/3e7f94300cec1bb78eec5bdf0078957c4b7c5d41))

- **skodaconnect**: Update baselib and use cryptography 3.3.2
  ([`43be1b2`](https://github.com/fhempy/fhempy/commit/43be1b2eff7b00cb378f460cedef315ce7e21ab1))

### Chores

- Update controls
  ([`07f4df4`](https://github.com/fhempy/fhempy/commit/07f4df4aa310d9144f1582240fccc664ae81c07f))


## v0.1.650 (2023-05-27)

### Chores

- **deps**: Bump pycryptodomex from 3.17 to 3.18.0
  ([#157](https://github.com/fhempy/fhempy/pull/157),
  [`1b642cb`](https://github.com/fhempy/fhempy/commit/1b642cb6f127c50bf85824a11519f332f0525564))

Bumps [pycryptodomex](https://github.com/Legrandin/pycryptodome) from 3.17 to 3.18.0. - [Release
  notes](https://github.com/Legrandin/pycryptodome/releases) -
  [Changelog](https://github.com/Legrandin/pycryptodome/blob/master/Changelog.rst) -
  [Commits](https://github.com/Legrandin/pycryptodome/compare/v3.17.0...v3.18.0)

--- updated-dependencies: - dependency-name: pycryptodomex dependency-type: direct:production

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump requests from 2.28.2 to 2.31.0 ([#158](https://github.com/fhempy/fhempy/pull/158),
  [`7d73a7d`](https://github.com/fhempy/fhempy/commit/7d73a7d09351b484f89efd988fd3cee789d7d7fa))

Bumps [requests](https://github.com/psf/requests) from 2.28.2 to 2.31.0. - [Release
  notes](https://github.com/psf/requests/releases) -
  [Changelog](https://github.com/psf/requests/blob/main/HISTORY.md) -
  [Commits](https://github.com/psf/requests/compare/v2.28.2...v2.31.0)

--- updated-dependencies: - dependency-name: requests dependency-type: direct:production

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump websockets from 10.4 to 11.0.3 ([#154](https://github.com/fhempy/fhempy/pull/154),
  [`3f0acee`](https://github.com/fhempy/fhempy/commit/3f0acee4bacacc16d72b79735e48a1dc82bbf9a4))

Bumps [websockets](https://github.com/aaugustin/websockets) from 10.4 to 11.0.3. - [Release
  notes](https://github.com/aaugustin/websockets/releases) -
  [Commits](https://github.com/aaugustin/websockets/compare/10.4...11.0.3)

--- updated-dependencies: - dependency-name: websockets dependency-type: direct:production

update-type: version-update:semver-major

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>


## v0.1.649 (2023-05-27)

### Bug Fixes

- **tuya**: Support locakeys with special characters. localkey is used from attr instead of define
  ([#156](https://github.com/fhempy/fhempy/pull/156),
  [`a0dad2b`](https://github.com/fhempy/fhempy/commit/a0dad2b3d09e78f746fab56f69e4ded593c68415))

### Features

- **esphome**: Update esphome to 2023.5.4
  ([`5e6a585`](https://github.com/fhempy/fhempy/commit/5e6a58516cb726c9e88b99e413b88481483ea462))

- **ikos**: New module for ikos hotels
  ([`6b0f38c`](https://github.com/fhempy/fhempy/commit/6b0f38c87305c67b9c2c4a196db694084d38b492))


## v0.1.648 (2023-04-20)

### Bug Fixes

- **fhempy**: Fix special characters in readings and device names
  ([`6ed1f18`](https://github.com/fhempy/fhempy/commit/6ed1f181579e6565df0d27afbc69adad53d460aa))

- **fhempy**: Fix special characters in readings and device names
  ([`e81d6d0`](https://github.com/fhempy/fhempy/commit/e81d6d009b37f7a9dfd18eadbe70fc2b88f707f3))

### Features

- **geizhals**: Add image and get store from offer 0
  ([`6b04f0c`](https://github.com/fhempy/fhempy/commit/6b04f0c8a364b4fad63e3131f80f0b72bfbce1d4))

- **geizhals**: Add image and get store from offer 0
  ([`0397ef4`](https://github.com/fhempy/fhempy/commit/0397ef4b35a8c2b3c53df0074cd986e73e53fcdd))


## v0.1.647 (2023-04-16)

### Bug Fixes

- **tuya**: Update aiotinytuya 1.12.3
  ([`46f8fa9`](https://github.com/fhempy/fhempy/commit/46f8fa960a518d493f82cb02651f1702c6b71396))


## v0.1.646 (2023-04-11)

### Features

- **mqtt_ha_discovery**: Mqtt HomeAssistant discovery support
  ([`34e04cf`](https://github.com/fhempy/fhempy/commit/34e04cf6c80d59a47360b0283f0ebc2058f1b0db))


## v0.1.645 (2023-04-09)

### Bug Fixes

- **kia_hyundai**: Fix login with lib update to 3.1.8
  ([`8e630af`](https://github.com/fhempy/fhempy/commit/8e630afceddf48d4620ccfe6fdb6b41ccb3901f0))


## v0.1.644 (2023-04-08)

### Bug Fixes

- **skodaconnect**: Minor improvements in BaseLib
  ([#140](https://github.com/fhempy/fhempy/pull/140),
  [`9033dbd`](https://github.com/fhempy/fhempy/commit/9033dbdb4ad9e2e7fd2a2f9483b2eff5377e2c3b))

- **tuya_cloud**: Add values in exception log
  ([`0d16830`](https://github.com/fhempy/fhempy/commit/0d16830b90a6c126f97cd0d2e21ce6563ffce67a))

### Features

- **esphome**: Update esphome to 2023.3.2
  ([`a4f81b2`](https://github.com/fhempy/fhempy/commit/a4f81b2f6b751d8191541878026a6ce3d6b6ae20))


## v0.1.643 (2023-03-25)

### Bug Fixes

- **zigbee2mqtt**: Fix z2m version reading again
  ([`e64b707`](https://github.com/fhempy/fhempy/commit/e64b7077b39335dab640cfe30d1972008d1705f7))


## v0.1.642 (2023-03-25)

### Bug Fixes

- **zigbee2mqtt**: Fix startup
  ([`4444db7`](https://github.com/fhempy/fhempy/commit/4444db7d4c4d1206b9e3df42d44b56f0d1c0838b))


## v0.1.641 (2023-03-25)

### Features

- **zigbee2mqtt**: Add z2m_version reading
  ([`ed09190`](https://github.com/fhempy/fhempy/commit/ed091906442f7de603a04632615d704598c83c5f))


## v0.1.640 (2023-03-25)

### Bug Fixes

- **wienernetze_smartmeter**: Clear cookies on login
  ([#136](https://github.com/fhempy/fhempy/pull/136),
  [`5567821`](https://github.com/fhempy/fhempy/commit/5567821ea4615c947f29dd2300decb1028ba9a34))


## v0.1.639 (2023-03-23)

### Bug Fixes

- **wienernetze_smartmeter**: Add more log output
  ([#136](https://github.com/fhempy/fhempy/pull/136),
  [`17f77a5`](https://github.com/fhempy/fhempy/commit/17f77a53c3415eddfa0aaf93ebe1352f07167dfe))


## v0.1.638 (2023-03-23)

### Bug Fixes

- **fhempy**: Handle github api rate limits on latest release check
  ([`564f7a1`](https://github.com/fhempy/fhempy/commit/564f7a1720d6fb36537e74bbf2953e093411fc4d))

### Chores

- Test manifest dependencies
  ([`c1ad29b`](https://github.com/fhempy/fhempy/commit/c1ad29b2b360f0afc7f8dee66fa933fe4e654662))

- Test manifest dependencies
  ([`48e7221`](https://github.com/fhempy/fhempy/commit/48e72218bd9914d8710a85e427bb6c6d94531231))

### Features

- **esphome**: Update lib to 2023.3.1
  ([`f3e9ecb`](https://github.com/fhempy/fhempy/commit/f3e9ecb7b9a8cc070c31a6d641f01b8ced6c18cd))

- **fhem_forum**: Support private messages
  ([`78eeb03`](https://github.com/fhempy/fhempy/commit/78eeb03b12ff3e47724355887f069da40349f7ad))


## v0.1.637 (2023-03-21)

### Chores

- **deps**: Bump importlib-metadata from 4.8.1 to 6.1.0
  ([#138](https://github.com/fhempy/fhempy/pull/138),
  [`ad9babe`](https://github.com/fhempy/fhempy/commit/ad9babe769213b56f732ffd497096b8374a41359))

- **deps**: Bump markdown2 from 2.4.2 to 2.4.8 ([#133](https://github.com/fhempy/fhempy/pull/133),
  [`592c4b2`](https://github.com/fhempy/fhempy/commit/592c4b229482fc6fc085a99e2d1514f06ac556a5))

Bumps [markdown2](https://github.com/trentm/python-markdown2) from 2.4.2 to 2.4.8. - [Release
  notes](https://github.com/trentm/python-markdown2/releases) -
  [Changelog](https://github.com/trentm/python-markdown2/blob/master/CHANGES.md) -
  [Commits](https://github.com/trentm/python-markdown2/compare/2.4.2...2.4.8)

--- updated-dependencies: - dependency-name: markdown2 dependency-type: direct:production

update-type: version-update:semver-patch

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump pycryptodomex from 3.16.0 to 3.17
  ([#135](https://github.com/fhempy/fhempy/pull/135),
  [`4e5aba1`](https://github.com/fhempy/fhempy/commit/4e5aba183dc20887d726df7ac0ff5350d5755b1b))

Bumps [pycryptodomex](https://github.com/Legrandin/pycryptodome) from 3.16.0 to 3.17. - [Release
  notes](https://github.com/Legrandin/pycryptodome/releases) -
  [Changelog](https://github.com/Legrandin/pycryptodome/blob/master/Changelog.rst) -
  [Commits](https://github.com/Legrandin/pycryptodome/compare/v3.16.0...v3.17.0)

--- updated-dependencies: - dependency-name: pycryptodomex dependency-type: direct:production

update-type: version-update:semver-minor

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

- **deps**: Bump requests from 2.26.0 to 2.28.2 ([#131](https://github.com/fhempy/fhempy/pull/131),
  [`aa913d3`](https://github.com/fhempy/fhempy/commit/aa913d3987e4b00991e51843fb4ba85d93610ff0))


## v0.1.636 (2023-03-21)

### Bug Fixes

- **volvo_software_update**: Fix update headers
  ([`d024d99`](https://github.com/fhempy/fhempy/commit/d024d994868fa5d8699746ee238079ee2e826415))


## v0.1.635 (2023-03-20)

### Bug Fixes

- **fhempy**: Fix perl syntax
  ([`09b4377`](https://github.com/fhempy/fhempy/commit/09b4377ebfacabf11f9747c1197b95835868c452))


## v0.1.634 (2023-03-20)

### Bug Fixes

- **fhempy**: Run received commands for max 300ms within fhem
  ([`18a26a2`](https://github.com/fhempy/fhempy/commit/18a26a2832d6039fe1d5719008acdb74bd62ecbb))


## v0.1.633 (2023-03-19)

### Bug Fixes

- **fhem_forum**: Support new forum software
  ([`2cb1134`](https://github.com/fhempy/fhempy/commit/2cb1134df4fb9d3796ead7344ddd64a206ee9637))


## v0.1.632 (2023-03-19)

### Bug Fixes

- **volvo_software_update**: Support new volvo urls, please update your url!
  ([`7b13a5e`](https://github.com/fhempy/fhempy/commit/7b13a5e966598e8b6b8a05e368791e424da76881))

- **wienernetze_smartmeter**: Add exception handling
  ([#136](https://github.com/fhempy/fhempy/pull/136),
  [`af66eb2`](https://github.com/fhempy/fhempy/commit/af66eb2fc5e5fcec40a7dab3224c64724ebbfda4))

### Features

- **aktionsfinder**: Support multiple arguments as search items
  ([`6e20578`](https://github.com/fhempy/fhempy/commit/6e20578d6222af26e3bb1c61aa4ae84928f02d7c))


## v0.1.631 (2023-03-18)

### Bug Fixes

- **fhempy**: Remove () in dev and reading names
  ([`19aadef`](https://github.com/fhempy/fhempy/commit/19aadefc5841063a929a34de83ee79a213ef61e7))


## v0.1.630 (2023-03-12)

### Bug Fixes

- **goodwe**: Fix reading names
  ([`0c466ca`](https://github.com/fhempy/fhempy/commit/0c466ca8d758bb6db595393cd5910bff35e91f16))


## v0.1.629 (2023-03-12)

### Chores

- Create .github/dependabot.yml
  ([`cdfa87b`](https://github.com/fhempy/fhempy/commit/cdfa87bb81eede1b17d05dfa1c98976e484e81b9))

- Update dependabot.yml
  ([`d8692e0`](https://github.com/fhempy/fhempy/commit/d8692e083b7bf3085d09665b4628b39fa5c18453))

### Features

- **goodwe**: New module for goodwe inverters
  ([`04a98f2`](https://github.com/fhempy/fhempy/commit/04a98f2d031387f477755d5bdc909f1212b3ba25))


## v0.1.628 (2023-03-11)

### Features

- **aktionsfinder**: New module aktionsfinder
  ([`4edcad3`](https://github.com/fhempy/fhempy/commit/4edcad3f30ec4e48027c6d97e0b2f6cbf777f6d9))

- **arp_presence**: Add icon
  ([`33f29c4`](https://github.com/fhempy/fhempy/commit/33f29c4a0b528edddcb95138a2465ca9ca332b65))

- **blue_connect**: Add icon
  ([`3ad3964`](https://github.com/fhempy/fhempy/commit/3ad396497972983244404d09d30e2e1a6f08e886))


## v0.1.627 (2023-03-11)

### Bug Fixes

- **kia_hyundai**: Fix dateutil requirement
  ([`c5dc94c`](https://github.com/fhempy/fhempy/commit/c5dc94c31b8d09efe84d8188be9c5497cbf9de10))


## v0.1.626 (2023-03-11)


## v0.1.625 (2023-03-11)

### Bug Fixes

- **kia_hyundai**: Add further dependencies which are missing in the base library
  ([`6f6134b`](https://github.com/fhempy/fhempy/commit/6f6134b8275d541755b6adecb2017eccf255dfef))


## v0.1.624 (2023-03-11)

### Bug Fixes

- **kia_hyundai**: Add missing pytz requirement
  ([`d5be5bf`](https://github.com/fhempy/fhempy/commit/d5be5bf255adf6fdd561068b2c17fb476dd8fef0))


## v0.1.623 (2023-03-11)

### Bug Fixes

- **kia_hyundai**: Use library instead of own code
  ([`51aa0b4`](https://github.com/fhempy/fhempy/commit/51aa0b47ff1ca814c89b70955ac20ccf89e25e31))

- **tuya**: Fix testcase by using aiotinytuya
  ([`148e2bb`](https://github.com/fhempy/fhempy/commit/148e2bbb481093addeafd768c7e6aef73a5be4f6))


## v0.1.622 (2023-03-11)

### Bug Fixes

- **tuya**: Use aiotinytuya
  ([`264f2db`](https://github.com/fhempy/fhempy/commit/264f2db8d7cfb1e4a1104789907c074c4727f00e))


## v0.1.621 (2023-03-11)

### Features

- **tuya**: Update to latest tinytuya release (1.11.0)
  ([`1740bf0`](https://github.com/fhempy/fhempy/commit/1740bf0ef90638ea63ca67709d89e4a89636c3d1))


## v0.1.620 (2023-03-10)

### Bug Fixes

- **wienernetze_smartmeter**: Fix login via logwien
  ([`99e0872`](https://github.com/fhempy/fhempy/commit/99e087231ab6db0672ea7cfcbb92359317fc32e4))


## v0.1.619 (2023-03-07)

### Bug Fixes

- **tuya**: Allow float values
  ([`1484727`](https://github.com/fhempy/fhempy/commit/148472771da6472610f2bb76dbfbea1e70c77d2e))


## v0.1.618 (2023-03-07)

### Bug Fixes

- **tuya**: Revert last change
  ([`bd66d41`](https://github.com/fhempy/fhempy/commit/bd66d414009c1c55556230476aed168f0da6f55a))


## v0.1.617 (2023-03-07)

### Bug Fixes

- **erelax_vaillant**: Use vaillant-netatmo-api library
  ([`bc61d49`](https://github.com/fhempy/fhempy/commit/bc61d49278f2c370ad1a8533e2caa1f34c00e49e))

- **tuya**: Retry connect on failure
  ([`a370795`](https://github.com/fhempy/fhempy/commit/a370795822976227b5b5b821a83c77738c77a291))


## v0.1.616 (2023-03-03)

### Bug Fixes

- **google_weather**: Update get images
  ([`91db97d`](https://github.com/fhempy/fhempy/commit/91db97d7060db5df6e31a4ac442da0947fd78ca3))


## v0.1.615 (2023-03-03)

### Bug Fixes

- **fhempy**: Update aiohttp to support Python 3.11
  ([`9a5975a`](https://github.com/fhempy/fhempy/commit/9a5975a4c69fc61717fbf29fb9e18b434b83d9f5))


## v0.1.614 (2023-03-03)

### Bug Fixes

- **tuya**: Colour_data = A, colour_data_v2 = B for rgb bulbs
  ([`022e2f1`](https://github.com/fhempy/fhempy/commit/022e2f1ccb9a1ad0148cfa38d8950d9c285911a8))


## v0.1.613 (2023-03-01)

### Bug Fixes

- **wienernetze_smartmeter**: Fix login ([#120](https://github.com/fhempy/fhempy/pull/120),
  [`542e308`](https://github.com/fhempy/fhempy/commit/542e308d4e8f23d856db59ac830235a827cd73af))


## v0.1.612 (2023-02-27)

### Bug Fixes

- **volvo**: Add domain in reading name
  ([`fb8f93c`](https://github.com/fhempy/fhempy/commit/fb8f93c6135b13813f6d3ccf4144739c58dd1074))


## v0.1.611 (2023-02-27)

### Bug Fixes

- **energie_gv_at**: Set label to 0 if no data received for that label
  ([`d88dc5d`](https://github.com/fhempy/fhempy/commit/d88dc5d6c0f1c7c2500acacf4bd23fe3b9d7afd7))

- **volvo**: Remove sunRoofOpen as currently not working, handle exceptions on update_readings
  ([`e8d8e45`](https://github.com/fhempy/fhempy/commit/e8d8e45d3564d9288fa24b171099c0510a928e1f))

### Features

- **fhempy**: Add set_icon method
  ([`42b4260`](https://github.com/fhempy/fhempy/commit/42b4260cf74dd7b0ef68d7353244fd9e06abf9b4))

- **tuya**: Support reset_energy
  ([`fb5f25f`](https://github.com/fhempy/fhempy/commit/fb5f25f36f0364cd4881d386b6b8ecc234dbee86))

- **tuya_cloud**: Support reset_energy
  ([`0a0b12c`](https://github.com/fhempy/fhempy/commit/0a0b12c90c2228f35d8c6d65df467c63a2b3f90e))


## v0.1.610 (2023-02-26)

### Bug Fixes

- **wienernetze_smartmeter**: Fix imports ([#120](https://github.com/fhempy/fhempy/pull/120),
  [`f1b2c80`](https://github.com/fhempy/fhempy/commit/f1b2c80317c298ac25fa2b1e5b7888fb993c3000))


## v0.1.609 (2023-02-26)

### Bug Fixes

- **tuya_cloud**: Fix wrong scale for some product ids
  ([`e1008d3`](https://github.com/fhempy/fhempy/commit/e1008d3e30de58290a1f9c69501fe3a4587ec3bf))


## v0.1.608 (2023-02-26)

### Bug Fixes

- **mitemp2**: Fix wrong number of arguments
  ([`b3f4066`](https://github.com/fhempy/fhempy/commit/b3f4066613e9cd2c4cd13f2cb75768134071ea2c))

- **wienernetze_smartmeter**: Update wiener netze api
  ([#120](https://github.com/fhempy/fhempy/pull/120),
  [`2f917c1`](https://github.com/fhempy/fhempy/commit/2f917c1ef286e85962f71d71cdfd10e560ffd051))


## v0.1.607 (2023-02-25)

### Bug Fixes

- **tuya**: Fix cur_power for prodid wifvoilfrqeo6hvu
  ([`b10a374`](https://github.com/fhempy/fhempy/commit/b10a374b63b8d837c993cfbbfb2432d8a2930b3e))

### Features

- **energie_gv_at**: Add more details about the current source of electricity
  ([`66ea3db`](https://github.com/fhempy/fhempy/commit/66ea3db36992876efa6879ba10c7a105d054470c))

- **volvo**: Initial release of volvo new api module
  ([`a69bd1b`](https://github.com/fhempy/fhempy/commit/a69bd1b42d399a66ccf5ad33a344a874f905aacc))

- **wienernetze_smartmeter**: Testing wiener netze smartmeter
  ([`c8cb33d`](https://github.com/fhempy/fhempy/commit/c8cb33dc342083afe8e985596f92ce56f6ed3728))


## v0.1.606 (2023-02-22)

### Features

- **tuya_cloud**: Add energy reading
  ([`1ad2090`](https://github.com/fhempy/fhempy/commit/1ad2090c455fb47903007b61f32bdf4d20e6d336))


## v0.1.605 (2023-02-22)

### Bug Fixes

- **tuya**: Fix energy formula
  ([`f2d25b7`](https://github.com/fhempy/fhempy/commit/f2d25b79d228967915693af4972deafda21ee887))


## v0.1.604 (2023-02-22)

### Features

- **tuya**: Add energy reading
  ([`7231691`](https://github.com/fhempy/fhempy/commit/72316919794aec137e9243ba4808a49667e99c9f))


## v0.1.603 (2023-02-20)

### Bug Fixes

- **fhempy**: Fix disable for modules without attributes
  ([`f85134d`](https://github.com/fhempy/fhempy/commit/f85134db71dd53d188fa9d3f3ceb8ae8e1598c23))


## v0.1.602 (2023-02-20)

### Bug Fixes

- **fhempy**: Fix disable ([#118](https://github.com/fhempy/fhempy/pull/118),
  [`fed397a`](https://github.com/fhempy/fhempy/commit/fed397afc36ef41e54907fdadc1deecc45299501))


## v0.1.601 (2023-02-20)

### Features

- **fhempy**: Activate disable attr for all fhempy modules
  ([#118](https://github.com/fhempy/fhempy/pull/118),
  [`0072cb6`](https://github.com/fhempy/fhempy/commit/0072cb6999b9727b60812e6c2393ea67d7c0d7e7))


## v0.1.600 (2023-02-20)

### Bug Fixes

- **spotify_connect_player**: Fix define
  ([`80df09c`](https://github.com/fhempy/fhempy/commit/80df09c1086cdb011801fd9cb8768dedd2ca074a))

### Features

- **fhempy**: Support disable attr for all fhempy devices
  ([`196ee60`](https://github.com/fhempy/fhempy/commit/196ee602d395310222f845d849a60c87a125b8f0))


## v0.1.599 (2023-02-19)

### Bug Fixes

- **fhempy**: Fix tests
  ([`e312537`](https://github.com/fhempy/fhempy/commit/e31253790b800197b656f6a721af48989a89723e))

- **fhempy**: Use set ? cache only when connected
  ([`1c59259`](https://github.com/fhempy/fhempy/commit/1c59259d4147e95cbec9dc0473ea261c8f7833bd))

### Features

- **tuya**: Add productid keym9qkuywghyrvs ([#128](https://github.com/fhempy/fhempy/pull/128),
  [`b5d9ec6`](https://github.com/fhempy/fhempy/commit/b5d9ec676e85fcb16c52a0e18dbfa68d2a6ba8bd))


## v0.1.598 (2023-02-17)

### Bug Fixes

- **fhempy**: Fix attr handling
  ([`58bf90d`](https://github.com/fhempy/fhempy/commit/58bf90d95a9146383385e680fa09954a1ebd5b51))

- **fhempy**: Fix attr handling 2
  ([`322cecb`](https://github.com/fhempy/fhempy/commit/322cecb2f6ea63701add23ddfe87f3b5a3a093a6))


## v0.1.597 (2023-02-17)

### Bug Fixes

- **fhempy**: Fix set error
  ([`d651009`](https://github.com/fhempy/fhempy/commit/d6510097548d04454c1efa8336ad7b5f2375a863))


## v0.1.596 (2023-02-17)

### Bug Fixes

- **fhempy**: Cleanup websocket message handling
  ([`8421824`](https://github.com/fhempy/fhempy/commit/84218242e3ca1c47a579a1c604256b7163b89899))

- **fhempy**: Use DevIo_SimpleRead
  ([`2fcc386`](https://github.com/fhempy/fhempy/commit/2fcc386484e96337646598874104a63f750c81c3))

### Features

- **fhempy**: Support set ? cache in BindingsIo
  ([`0615960`](https://github.com/fhempy/fhempy/commit/061596046f72d0ceb61e6f677913630f4104c164))


## v0.1.595 (2023-02-08)

### Bug Fixes

- **fhempy**: Fix deep recursion
  ([`685c12e`](https://github.com/fhempy/fhempy/commit/685c12e84bc0eef454c9cd9b1088667d25fd19da))


## v0.1.594 (2023-02-08)

### Bug Fixes

- **fhempy**: Do not drop messags on high load
  ([`30b43dd`](https://github.com/fhempy/fhempy/commit/30b43ddc069d159a785943d11dd3eb3bde595e0d))

- **fhempy**: Increase fhem timeout to 180s
  ([`919b5c3`](https://github.com/fhempy/fhempy/commit/919b5c3429c59bb3364c07d79c06dddd186936d7))

- **fhempy**: Support Python 3.9 and higher
  ([`1a672c5`](https://github.com/fhempy/fhempy/commit/1a672c582fc8e1651f832e933f3f6c37bb427c23))

- **tuya_cloud**: Do not update readings if they didn't change - reduce load on fhem
  ([`7bd27bb`](https://github.com/fhempy/fhempy/commit/7bd27bb252b3bc220096e3e4e777048f5386cf6c))


## v0.1.593 (2023-02-05)

### Bug Fixes

- **fhempy**: Revert readingsBulkUpdate lock
  ([`dada627`](https://github.com/fhempy/fhempy/commit/dada6278574018b4b19890859978149c218b701b))


## v0.1.592 (2023-02-04)

### Bug Fixes

- **fhempy**: Revert ping/pong support
  ([`ff5a3b3`](https://github.com/fhempy/fhempy/commit/ff5a3b33d37635c94a24c9db05508ad652228631))


## v0.1.591 (2023-02-04)

### Bug Fixes

- **fhempy**: Fix websocket ping/pong
  ([`5ab09fc`](https://github.com/fhempy/fhempy/commit/5ab09fc28bacde1277d9f25459f41cf817d41434))


## v0.1.590 (2023-02-04)

### Bug Fixes

- **fhempy**: Do not mix different readingsBulkUpdates, increase fhem timeout to 180s
  ([`b0d377e`](https://github.com/fhempy/fhempy/commit/b0d377ed80f26ea069d53d856343cc53e79568b6))

- **fhempy**: Support websocket ping/pong
  ([`814c009`](https://github.com/fhempy/fhempy/commit/814c009a06e1a42b80fbbc15c4f380fc471ae193))


## v0.1.589 (2023-02-03)

### Bug Fixes

- **tuya**: Set DEVICEID for offline devices
  ([`4bc9951`](https://github.com/fhempy/fhempy/commit/4bc9951faf0a24e867f484f1d61add681bdc64b0))

### Chores

- Always update controls first
  ([`25e86d3`](https://github.com/fhempy/fhempy/commit/25e86d3d54501ff871287b7cdf17379a6b0c44c1))


## v0.1.588 (2023-02-02)

### Bug Fixes

- **fhempy**: Fix checkIfDeviceExists, log error when fhem takes longer than 5s, ensure BeginUpdate
  call before EndUpdate
  ([`40119f9`](https://github.com/fhempy/fhempy/commit/40119f97e0643898e115827450b2bd968a23d47b))

- **fhempy**: Fix NO RESPONSE in some situations
  ([`9b05dba`](https://github.com/fhempy/fhempy/commit/9b05dba39fc7442de602a94bef0612283ab17e93))

- **fhempy**: Update websockets library
  ([`fc18898`](https://github.com/fhempy/fhempy/commit/fc18898fb559a97779d476b6f0f0e9aeaeb89220))

- **tuya_cloud**: Fix undefine
  ([`cc06489`](https://github.com/fhempy/fhempy/commit/cc06489669512bfdc32d24ab264043a038414f86))

### Features

- **fhempy**: Enable readme again
  ([`761dc85`](https://github.com/fhempy/fhempy/commit/761dc853a23e1c8a7fd6f7806838d30d74db7a50))

- **fhempy**: Log error when fhempy took longer than 1s to reply to fhem
  ([`af15f07`](https://github.com/fhempy/fhempy/commit/af15f073bc51c63cb2a5fe72fcb52933b19abdce))


## v0.1.587 (2023-02-01)

### Bug Fixes

- **fhempy**: Always handle messages on the receiver queue
  ([`bbeb97c`](https://github.com/fhempy/fhempy/commit/bbeb97c467c9d7a5f2046044081567540bd71fa4))


## v0.1.586 (2023-02-01)

### Bug Fixes

- **blue_connect**: Remove rssi as it is covered within core ble
  ([`a30591f`](https://github.com/fhempy/fhempy/commit/a30591f1bf5708f9f2acf7a6323e6737a845343d))

### Features

- **fhempy**: Set rssi reading for all ble devices
  ([`faa743a`](https://github.com/fhempy/fhempy/commit/faa743a81875a39886723b36d61e75618fac0834))


## v0.1.585 (2023-01-31)

### Bug Fixes

- **fhempy**: Add devicename to log output
  ([`c928e23`](https://github.com/fhempy/fhempy/commit/c928e23a1962a157359391583de5448b16563c69))

- **fhempy**: Update devStateIcon for all users
  ([`b438bcc`](https://github.com/fhempy/fhempy/commit/b438bccf2f4d3c6cf2725544aaacd125b545d7a7))


## v0.1.584 (2023-01-31)

### Bug Fixes

- **fhempy**: Change init_done response to int
  ([`c0a1b9b`](https://github.com/fhempy/fhempy/commit/c0a1b9bcd86469f67929ffb638129e7e371464fa))


## v0.1.583 (2023-01-31)

### Bug Fixes

- **fhempy**: Update attr_ver
  ([`83ac51d`](https://github.com/fhempy/fhempy/commit/83ac51de976afbae6b88aefb2f9cb70560df1e2c))


## v0.1.582 (2023-01-31)

### Bug Fixes

- **fhempy**: Do not skip messages older than 10s
  ([`afc3961`](https://github.com/fhempy/fhempy/commit/afc39612a91a370fe670591e6eb83a8da6144414))

- **fhempy**: Fix restart button
  ([`253fb16`](https://github.com/fhempy/fhempy/commit/253fb16b9e3c63538e35761c3656465e5214a59e))

- **tuya_cloud**: Fix warning when searching for DEVICEID
  ([`4e8f80e`](https://github.com/fhempy/fhempy/commit/4e8f80eb0f8b62aa3ffc6986e16bf7be7637f8e5))


## v0.1.581 (2023-01-31)

### Bug Fixes

- **fhempy**: Add logging if readingsBeginUpdate call is missing
  ([`fd893dd`](https://github.com/fhempy/fhempy/commit/fd893dd6ce81428b703fd41e14be4dade3df3115))


## v0.1.580 (2023-01-29)

### Bug Fixes

- **fhempy**: Change PYTHONTYPE to FHEMPYTYPE
  ([`b8d464e`](https://github.com/fhempy/fhempy/commit/b8d464e90fab9a0718c63e0c2b948f424f307048))

- **fhempy**: Handle WARNINGS in log message
  ([`2d19476`](https://github.com/fhempy/fhempy/commit/2d194760ce40905b01293dbb7b978f3cfc69cda7))

- **fhempy**: Update text for hard restart
  ([`22fe106`](https://github.com/fhempy/fhempy/commit/22fe106d93e89e5343d533ceaeccc7c959376950))

### Features

- **tuya_cloud**: Create only devices which do not exist as tuya or tuya_cloud device
  ([`299f393`](https://github.com/fhempy/fhempy/commit/299f393a65d176b3ca26396fc7084a5fc6803d63))


## v0.1.579 (2023-01-29)

### Features

- **fhempy**: Add restart button
  ([`13c93d1`](https://github.com/fhempy/fhempy/commit/13c93d1d8d5c16218618d3daf180e861f68b75d1))


## v0.1.578 (2023-01-26)

### Features

- **fhempy**: Support debug with verbose 5
  ([`6d96d9b`](https://github.com/fhempy/fhempy/commit/6d96d9b71a6eba1914b0faef3a5098cd2b9554ef))


## v0.1.577 (2023-01-26)


## v0.1.576 (2023-01-26)

### Bug Fixes

- **fhempy**: Debug log cleanup
  ([`7a54c9d`](https://github.com/fhempy/fhempy/commit/7a54c9d04a12c6531fb92b8eb53da88f7724e5ba))

### Features

- **fhempy**: Update devStateIcon
  ([`69ba9e1`](https://github.com/fhempy/fhempy/commit/69ba9e1e521eca19bd5853e24f1953a20c4bb748))

- **fhempy**: Update devStateIcon
  ([`457d60b`](https://github.com/fhempy/fhempy/commit/457d60bfbd3196b2d1629f29cdcdd05300a875e7))


## v0.1.575 (2023-01-24)

### Bug Fixes

- **tuya**: Try to reconnect every 15s
  ([`8f13ab2`](https://github.com/fhempy/fhempy/commit/8f13ab2b12639afc844ea594ade19653cb603cc1))


## v0.1.574 (2023-01-24)


## v0.1.573 (2023-01-24)

### Bug Fixes

- **tuya**: Proper import of fhempy tinytuya
  ([`d9eb64b`](https://github.com/fhempy/fhempy/commit/d9eb64bbe783d23a34b78bc0850b3b731cd6a766))


## v0.1.572 (2023-01-24)

### Bug Fixes

- **eq3bt**: Fix set comfort
  ([`c4c0d57`](https://github.com/fhempy/fhempy/commit/c4c0d576c8d9578a1865ec721fbc9a1c3c09a97f))


## v0.1.571 (2023-01-23)

### Features

- **tuya**: Support logging in tt core
  ([`495a85a`](https://github.com/fhempy/fhempy/commit/495a85a24ff07d674ab1735799846c3532ff347d))


## v0.1.570 (2023-01-23)

### Bug Fixes

- **tuya**: Fix update loops
  ([`28b66c8`](https://github.com/fhempy/fhempy/commit/28b66c8076981c9af2251e4d7e19c4cf77dfc97f))


## v0.1.569 (2023-01-23)

### Bug Fixes

- **fhempy**: Use services property as get_services is deprecated
  ([`6930105`](https://github.com/fhempy/fhempy/commit/6930105cb48097ae7decd040cbe5debc22e666bf))

### Features

- **esphome**: Update to 2022.12.5
  ([`9007f0e`](https://github.com/fhempy/fhempy/commit/9007f0e606c9f6a73da82675acca2bad4eea26be))


## v0.1.568 (2023-01-23)

### Bug Fixes

- **fhempy**: Fix unknown bluetooth manufacturer error
  ([`376aaa1`](https://github.com/fhempy/fhempy/commit/376aaa14dca71fef5e29844916b8ab6aa319cb69))


## v0.1.567 (2023-01-21)

### Bug Fixes

- **tuya**: Fix factor 10 for productid 37mnhia3pojleqfh
  ([`4e9f479`](https://github.com/fhempy/fhempy/commit/4e9f479d9c254a587450f81e93fd0038cf88a5f9))

- **tuya_cloud**: Create device with tuya_cloud_DEVICEID
  ([`39b8bf0`](https://github.com/fhempy/fhempy/commit/39b8bf050271e477d7431c7d49ed36dd0cfc893d))


## v0.1.566 (2023-01-20)

### Bug Fixes

- **tuya**: Do not poll device on scan
  ([`7540c16`](https://github.com/fhempy/fhempy/commit/7540c16b96255e1f0eebd68a37ceaa3fc216f8e7))


## v0.1.565 (2023-01-20)

### Bug Fixes

- **tuya**: Fix another possible high load bug
  ([`735f0f0`](https://github.com/fhempy/fhempy/commit/735f0f0ff0ec06dfbf8f65faea084bad6af0e893))


## v0.1.564 (2023-01-20)

### Bug Fixes

- **tuya**: Possible high load fix
  ([`f177628`](https://github.com/fhempy/fhempy/commit/f177628924616669e159d47f7482b2961fb32aa3))

### Features

- **esphome**: Update esphome library
  ([`5ba11a9`](https://github.com/fhempy/fhempy/commit/5ba11a9f2621b7623e49373f527a77a73ae761aa))


## v0.1.563 (2023-01-19)

### Bug Fixes

- **tuya**: Do not run update_readings in parallel
  ([`43a588e`](https://github.com/fhempy/fhempy/commit/43a588ef989f50f9b46526c8d4a1bfe50d57b793))


## v0.1.562 (2023-01-19)

### Features

- **tuya**: Show error message in state reading on getdevices error
  ([`f1ebfb2`](https://github.com/fhempy/fhempy/commit/f1ebfb2007e0c59aba768908b44eb7303de831b6))


## v0.1.561 (2023-01-17)

### Bug Fixes

- **blue_connect**: Write gatt event when not connected - lib automatically reconnects
  ([`29b71c0`](https://github.com/fhempy/fhempy/commit/29b71c0714bcfdecce42a126488ecd64952b2a4c))

- **mitemp2**: Notifications are enabled in ble lib
  ([`75918bf`](https://github.com/fhempy/fhempy/commit/75918bfa09ec8c40be88c3fefa5b92b2ac558040))

### Features

- **blue_connect**: Support blue_connect restart
  ([`1d6cb45`](https://github.com/fhempy/fhempy/commit/1d6cb458451a5cdfbae03349b2a012a23f640f27))


## v0.1.560 (2023-01-17)

### Bug Fixes

- **fhempy**: Bluetooth fixes
  ([`68db2d6`](https://github.com/fhempy/fhempy/commit/68db2d6e1bbfda46f3287a84cb457537cb224e6e))

- **fhempy**: Disable asyncio debug
  ([`b08559b`](https://github.com/fhempy/fhempy/commit/b08559bc64382b26e91bd5aef984e0c78f2b8d2d))

- **skodaconnect**: Skoda Connect Update BaseLib ([#121](https://github.com/fhempy/fhempy/pull/121),
  [`08a363f`](https://github.com/fhempy/fhempy/commit/08a363f989cf4cb399455c96cbd104633155b5cc))


## v0.1.559 (2023-01-16)

### Bug Fixes

- **fhempy**: Services not working, use get_services()
  ([`fbea26f`](https://github.com/fhempy/fhempy/commit/fbea26f3d15b7bdc5384b9c84fa18d3c75bfc2fa))


## v0.1.558 (2023-01-16)

### Bug Fixes

- **fhempy**: Fix ble notification subscription
  ([`a3fc5e5`](https://github.com/fhempy/fhempy/commit/a3fc5e5f412a9cbd232ff70601ecbeb76b9d7660))


## v0.1.557 (2023-01-16)

### Bug Fixes

- **eq3bt**: Add exception instead of error logging
  ([`7a6c2bc`](https://github.com/fhempy/fhempy/commit/7a6c2bca20bae055b96fa8deaeff41dd37035375))

- **eq3bt**: Handle timeout
  ([`c18783e`](https://github.com/fhempy/fhempy/commit/c18783e52f7c23a161e1f09ff4a415681e764171))

- **fhempy**: Fix bluetooth reconnect
  ([`5a6b6bc`](https://github.com/fhempy/fhempy/commit/5a6b6bc94c998ac1ce8a027fe5d6622d5d0288e7))

- **fhempy**: Increase timeout
  ([`6c9166b`](https://github.com/fhempy/fhempy/commit/6c9166b81a956d2c88f55c84abf1cae46230ea2a))


## v0.1.556 (2023-01-15)


## v0.1.555 (2023-01-15)

### Bug Fixes

- **ble_reset**: Add missing import
  ([`c5f3c55`](https://github.com/fhempy/fhempy/commit/c5f3c55ccd0dab6cc6afbce5ff505ec619fa54e7))

- **ble_reset**: New ble reset based on bluetooth-auto-recovery lib
  ([`0fed3e7`](https://github.com/fhempy/fhempy/commit/0fed3e74c247a43136f99fa03d9404752de3b2d7))

- **blue_connect**: Bluetoothle core fixes for reconnects
  ([`0cce921`](https://github.com/fhempy/fhempy/commit/0cce921a725dc0f9fca6a2c86beef9bc8d26342e))

- **blue_connect**: Connect only when not connected
  ([`5f2d39e`](https://github.com/fhempy/fhempy/commit/5f2d39e6db366c0eb771fb3f586b8e2656b62376))

- **blue_connect**: Stop loop when cancelled
  ([`380d9aa`](https://github.com/fhempy/fhempy/commit/380d9aa739a85d35a4cfbfeb61f555aa404c2ba7))

- **discover_ble**: Update bleak library
  ([`3e46df8`](https://github.com/fhempy/fhempy/commit/3e46df892a52c9abfc8d8b70debe05732d747ddf))

- **eq3bt**: Add await for disconnect
  ([`80edfcc`](https://github.com/fhempy/fhempy/commit/80edfccc9b7ef49aa9f29178661b64cfaeeced67))

- **eq3bt**: Bleak fixes
  ([`56365a3`](https://github.com/fhempy/fhempy/commit/56365a3fe7f555a63faaa889bc4c5852aca82604))

- **eq3bt**: Fix arguments
  ([`fe7d56c`](https://github.com/fhempy/fhempy/commit/fe7d56cdf259c5ee43d99a15786c943ff812b0f8))

- **eq3bt**: Fix circular import
  ([`f1240b2`](https://github.com/fhempy/fhempy/commit/f1240b2bc28526c78ce99560cd6b8c059b62d114))

- **eq3bt**: Fix notification callback argument
  ([`c35c354`](https://github.com/fhempy/fhempy/commit/c35c354b25552f90b20ef65b41b081e4aad62bc5))

- **eq3bt**: Remove presence reading, stop loop on cancel
  ([`5a3b1a1`](https://github.com/fhempy/fhempy/commit/5a3b1a12f2643d9e74e9b8a7824255737b48dc2e))

- **eq3bt**: Use bleak library
  ([`6de3ef2`](https://github.com/fhempy/fhempy/commit/6de3ef29648d839e369fb0b2ec40dfef29964b53))

- **eq3bt**: Use uuid instead of handle
  ([`97947c2`](https://github.com/fhempy/fhempy/commit/97947c2b1e6285a83d1f8f4aa766268dbcbf13d2))

- **eq3bt**: Wait a few seconds after each thermostat query, fix friday schedule query
  ([`fe0d183`](https://github.com/fhempy/fhempy/commit/fe0d18372c0cc596534c068e45b917e3625ad123))

- **fhempy**: Add bluetooth libs to modules instead of fhempy installation requirement
  ([`a0d321e`](https://github.com/fhempy/fhempy/commit/a0d321edd045109eb50f0ecabaafd48055be37fb))

- **fhempy**: Ble disconnect only when connected
  ([`598b4f8`](https://github.com/fhempy/fhempy/commit/598b4f8e17f71ee66847e534bbedcc873e91adc7))

- **fhempy**: Fix BluetoothLE update_adapters
  ([`e6b91f8`](https://github.com/fhempy/fhempy/commit/e6b91f8f5af1d3308aaa9cf85ddc8d35e4beb217))

- **fhempy**: Remove old bluepy library
  ([`6f8b046`](https://github.com/fhempy/fhempy/commit/6f8b0469d1b59ce83aba4901c757763909f50f7f))

- **gfprobt**: Fix circular import
  ([`c09a74c`](https://github.com/fhempy/fhempy/commit/c09a74c4eec0e32154467e48a20f856fc8356be0))

- **gfprobt**: Use bleak library
  ([`407eec6`](https://github.com/fhempy/fhempy/commit/407eec69cd5be79d0c3b0fc52cf3f766d89d4e8a))

- **mitemp2**: Fix circular import
  ([`3828bad`](https://github.com/fhempy/fhempy/commit/3828badb3af7c2bc18eefb57cbc703bf396fe090))

- **mitemp2**: Setup notify before write
  ([`5cb7ba1`](https://github.com/fhempy/fhempy/commit/5cb7ba10148dcc663875266176131b9d588a5ae2))

- **mitemp2**: Use bleak library
  ([`3ff7d74`](https://github.com/fhempy/fhempy/commit/3ff7d7478ecb78f6c67952045203ce91fad28d63))

### Features

- **fhempy**: Add restart icon and change colour of update icon if update available
  ([`ed8342d`](https://github.com/fhempy/fhempy/commit/ed8342dc4e742e94026f0c9055957c3663a1e244))


## v0.1.554 (2023-01-13)

### Bug Fixes

- **fhempy**: Fix bluetoothle core
  ([`5db91b5`](https://github.com/fhempy/fhempy/commit/5db91b53ebf85713c744253eebd3e5e11be28189))


## v0.1.553 (2023-01-13)


## v0.1.552 (2023-01-12)

### Bug Fixes

- **blue_connect**: Fix register_disconnect_listener
  ([`21d01fc`](https://github.com/fhempy/fhempy/commit/21d01fcb24e355e2eaab56e4b89f3fa5e1d3bd5b))


## v0.1.551 (2023-01-12)

### Bug Fixes

- **blue_connect**: Use fhempy bluetoothle core
  ([`2c31854`](https://github.com/fhempy/fhempy/commit/2c31854f4bab7bedfbc6b4a84789fc9511525406))

### Features

- **fhempy**: Add bleak bluetooth support
  ([`109d88f`](https://github.com/fhempy/fhempy/commit/109d88f767c61d29944d62ba137ef9c6c3bb4652))


## v0.1.550 (2023-01-10)

### Bug Fixes

- **blue_connect**: Disconnect on Undefine, wait 30s if device couldn't be discovered
  ([`26ae0fe`](https://github.com/fhempy/fhempy/commit/26ae0fef29cbbd56e1c185a931905b67cd8c6155))

- **blue_connect**: Fix max ph value
  ([`88d2333`](https://github.com/fhempy/fhempy/commit/88d23335e99e44618abbee30efbd1277bd601dac))

- **blue_connect**: Set variable to None on disconnect, change exception logging
  ([`6e1957d`](https://github.com/fhempy/fhempy/commit/6e1957d5ffd85b9fe7aae797809ec36b4b8ab7d4))

### Features

- **blue_connect**: Add connection reading
  ([`b3eddac`](https://github.com/fhempy/fhempy/commit/b3eddac38715039bdd972e35493beab5b5b2f713))


## v0.1.549 (2023-01-10)

### Bug Fixes

- **blue_connect**: Fix bleak connection
  ([`92beb09`](https://github.com/fhempy/fhempy/commit/92beb09a0d1afa9edd83014ec772d34052a830f4))

- **blue_connect**: Fix Undefine if no task started yet
  ([`8ef8f5d`](https://github.com/fhempy/fhempy/commit/8ef8f5dcc2058a73ffe3c85451172cad269d9e0e))

- **tuya**: Fix master_switch error in log
  ([`c245438`](https://github.com/fhempy/fhempy/commit/c245438c58d37a62db9632cf9fecaa5631c26357))


## v0.1.548 (2023-01-10)

### Bug Fixes

- **blue_connect**: Testing use of bleak instead of bluepy
  ([`0a6d93d`](https://github.com/fhempy/fhempy/commit/0a6d93dbc0f965b92cfb275f9a64bc6fdd8ff2e5))


## v0.1.547 (2023-01-08)

### Features

- **tuya**: Change to colour mode when changing colour data
  ([`5c64e4d`](https://github.com/fhempy/fhempy/commit/5c64e4d0fd9254b7178097b6460528e15c7d50bf))


## v0.1.546 (2023-01-08)

### Features

- **tuya**: Add generic master switch detection
  ([`65c4023`](https://github.com/fhempy/fhempy/commit/65c40239d381277e46bc417bdbc3f5f85f848e62))


## v0.1.545 (2023-01-07)

### Bug Fixes

- **tuya**: Fix RGB colour_data_v2
  ([`c991e09`](https://github.com/fhempy/fhempy/commit/c991e0940ce8213ebac3b803d243dc0174e90257))


## v0.1.544 (2023-01-07)

### Bug Fixes

- **meross**: Fix http api calls by meross-iot lib upgrade
  ([`f17047d`](https://github.com/fhempy/fhempy/commit/f17047d7fd8e40f478c503df3cd4b43e3d579a78))


## v0.1.543 (2023-01-06)

### Bug Fixes

- **fhempy**: Increase timeouts for function handling as fhem answers sometimes take more time on
  high load
  ([`e3693a2`](https://github.com/fhempy/fhempy/commit/e3693a297cf05d5c7783c80c887193478bae0eb5))


## v0.1.542 (2023-01-06)

### Bug Fixes

- **skodaconnect**: Update BaseLib to 1.3.2 ([#115](https://github.com/fhempy/fhempy/pull/115),
  [`dbbb549`](https://github.com/fhempy/fhempy/commit/dbbb549d81dd876f1dead23fac0b2619cf03e6e6))

* Update BaseLib to 1.3.0 (New token handling URLs)

* Update BaseLib to 1.3.2, Modify skodaconnect.py to work with BaseLib > 1.3.0

### Features

- **tuya**: Add error handling if getdevices returns error from tuya cloud
  ([`175d35a`](https://github.com/fhempy/fhempy/commit/175d35a7f6bd97400c2d5c7bf51c4fc0f8142dfe))


## v0.1.541 (2023-01-05)

### Bug Fixes

- **fhempy**: Fix device rename
  ([`4f1f5ea`](https://github.com/fhempy/fhempy/commit/4f1f5ea1979fd9810c3364696768dd627e35b238))


## v0.1.540 (2023-01-04)

### Bug Fixes

- **skodaconnect**: Update BaseLib to 1.3.0 (New token handling URLs)
  ([#111](https://github.com/fhempy/fhempy/pull/111),
  [`8d4f53e`](https://github.com/fhempy/fhempy/commit/8d4f53e8a78f45669833a1db4c27f737b753ec8a))


## v0.1.539 (2023-01-04)

### Bug Fixes

- **fhempy**: Create fhempy_log only on first setup
  ([`309ce46`](https://github.com/fhempy/fhempy/commit/309ce46ef504f592d483c8ff625522f18f381141))


## v0.1.538 (2023-01-02)

### Bug Fixes

- **fhempy**: Fix fhempy_log
  ([`b5125ab`](https://github.com/fhempy/fhempy/commit/b5125abfcd4ecff0609d15453cbb335f6500afc2))


## v0.1.537 (2023-01-02)

### Bug Fixes

- **fhempy**: Fix fhempy_log creation
  ([`b3d3f76`](https://github.com/fhempy/fhempy/commit/b3d3f766f0409e6441288a295229559bd965bf32))


## v0.1.536 (2023-01-02)

### Bug Fixes

- **blue_connect**: Remove unknown_handle_18 reading
  ([`729aac3`](https://github.com/fhempy/fhempy/commit/729aac323d986f532acaaf764bc8ec5ecd04afb6))

- **fhempy**: Create fhempy_log only if it doesn't exist
  ([`781adc1`](https://github.com/fhempy/fhempy/commit/781adc195159dbce5750053ef1c93603c2807246))

- **fhempy**: Use get_fhempy_root()
  ([`11bb24a`](https://github.com/fhempy/fhempy/commit/11bb24a23a28039f3a70f7221c53c6edc599890b))

- **gree_climate**: Fix discovery loop creating too many open udp sockets
  ([`edba7e9`](https://github.com/fhempy/fhempy/commit/edba7e962219eb155ccef3c6e1569563b565d416))

- **tuya**: Fix incorrect scaled values
  ([`ac3c4a3`](https://github.com/fhempy/fhempy/commit/ac3c4a37491e876c78b09ee38e3d7fa98dfe1362))

### Features

- **fhempy**: Add get_fhempy_root()
  ([`410fa8e`](https://github.com/fhempy/fhempy/commit/410fa8e6ddf0e5824095530c49bd4c6fcb687664))

- **fhempy**: Add restart info in state reading
  ([`bf3b54d`](https://github.com/fhempy/fhempy/commit/bf3b54dc422692022a350255fcd260692dcccc4f))

- **tuya**: Support colour_data reading
  ([`d7e3241`](https://github.com/fhempy/fhempy/commit/d7e3241b9bbd9f91fbc0c24d8e4b36324c152dc9))


## v0.1.535 (2022-12-20)

### Bug Fixes

- **tuya**: Fix device IAYz2WK1th0cMLmL
  ([`500fcd1`](https://github.com/fhempy/fhempy/commit/500fcd175d602024ed9504870fef5d546a244b69))


## v0.1.534 (2022-12-18)

### Bug Fixes

- **tuya**: Connect to cloud only if no tuya attr available
  ([`b624b1e`](https://github.com/fhempy/fhempy/commit/b624b1e43add88c0ab9f085207eae28a265898d5))


## v0.1.533 (2022-12-18)

### Bug Fixes

- **tuya**: Fix thermostat productid IAYz2WK1th0cMLmL values
  ([`21cca36`](https://github.com/fhempy/fhempy/commit/21cca36d3bd41113780eeef27ecbd6d1ef3c4100))


## v0.1.532 (2022-12-17)

### Bug Fixes

- **tuya**: Fix value scaling
  ([`fb32943`](https://github.com/fhempy/fhempy/commit/fb329431728c5830c3fcf84ae97829861638e4ec))


## v0.1.531 (2022-12-17)

### Bug Fixes

- **fhempy**: Create fhempy_log device
  ([`82e63b7`](https://github.com/fhempy/fhempy/commit/82e63b710de1045f822204d6a9fa8d8485cf717f))

- **tuya**: Fix step/scale usage for integer values
  ([`170181b`](https://github.com/fhempy/fhempy/commit/170181b10aa3bde9da015263da0fc404fa98fd81))


## v0.1.530 (2022-12-17)

### Bug Fixes

- **tuya**: Fix cur_voltage scale
  ([`8220acb`](https://github.com/fhempy/fhempy/commit/8220acb1abcd8a6de2d961f2b7d685e03cf25482))


## v0.1.529 (2022-12-17)

### Bug Fixes

- **fhempy**: Expand Container Check for Kubernetes
  ([#108](https://github.com/fhempy/fhempy/pull/108),
  [`529f46c`](https://github.com/fhempy/fhempy/commit/529f46c956a0b6459271856e799511139714bbff))

- **fhempy**: Release readingsBeginUpdate lock after 120s if no readingsEndUpdate received
  ([`3607d18`](https://github.com/fhempy/fhempy/commit/3607d18ececf487cf32c60882edd1b84000c4b66))

- **fhempy**: Support kubernetes
  ([`e7be7ac`](https://github.com/fhempy/fhempy/commit/e7be7ac30b00e17a1796515e564e636f2a731bb2))


## v0.1.528 (2022-12-17)

### Features

- **tuya**: Support v3.4 devices, fix "no reading updates"
  ([`cc1414b`](https://github.com/fhempy/fhempy/commit/cc1414b6b039e597ed659d7cb4a3e4e12bcbed56))


## v0.1.527 (2022-12-11)

### Bug Fixes

- **fhempy**: Replace cryptography with pycryptodome
  ([`a4965a3`](https://github.com/fhempy/fhempy/commit/a4965a31877c4417007f13ab7bf8fed0a66cabaa))


## v0.1.526 (2022-12-05)

### Bug Fixes

- **blue_connect**: Change salt to salinity
  ([`4880b33`](https://github.com/fhempy/fhempy/commit/4880b338ff1396d0c6b499e2e69ede0bd24827fc))

- **energie_gv_at**: Fix update interval
  ([`c02acd9`](https://github.com/fhempy/fhempy/commit/c02acd9422a6391fcd7d5ba22991270293a909ce))

### Chores

- Add energie_gv_at
  ([`72e7a37`](https://github.com/fhempy/fhempy/commit/72e7a379aad97c6a467979c085486c083c319748))

### Features

- **blue_connect**: Support salt and conductivity
  ([`3e78ef7`](https://github.com/fhempy/fhempy/commit/3e78ef781555ae083f783b9ba23ec4489c3bf132))


## v0.1.525 (2022-12-04)

### Features

- **energie_gv_at**: Add module to retrieve hours for energy saving
  ([`0ab3689`](https://github.com/fhempy/fhempy/commit/0ab3689750842dc7834739cb72c83df9f073d9fe))


## v0.1.524 (2022-11-26)

### Bug Fixes

- **github_backup**: Handle upload error
  ([`d5d3a86`](https://github.com/fhempy/fhempy/commit/d5d3a8631dbb350603e4288fbac5dda66a06b98f))


## v0.1.523 (2022-11-26)

### Bug Fixes

- **fusionsolar**: Use pycryptodome, re-login on error
  ([`1427342`](https://github.com/fhempy/fhempy/commit/1427342f2c547c411276e5821a7a37feadfea8df))

### Chores

- Fetch all commits ([#107](https://github.com/fhempy/fhempy/pull/107),
  [`e968bcf`](https://github.com/fhempy/fhempy/commit/e968bcf6092b8dce0943f2e6d78f7a5c53865fca))

* Update fhem_test.yml

fetch all commits

* action: auto update controls

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>


## v0.1.522 (2022-11-21)

### Bug Fixes

- **fusionsolar**: Fix region
  ([`f1a49f0`](https://github.com/fhempy/fhempy/commit/f1a49f0b9ddaeb3e120962cc0469159548e508b2))

### Features

- **fusionsolar**: Add more signals data, fix empty battery error
  ([`07df9c1`](https://github.com/fhempy/fhempy/commit/07df9c10af8f7ce468a9c0016c2a04963386dbbd))


## v0.1.521 (2022-11-21)

### Bug Fixes

- **tuya**: Add connection check loop
  ([`32942f4`](https://github.com/fhempy/fhempy/commit/32942f4dc3e2e022d8876e6c5d7898bf861a92d8))


## v0.1.520 (2022-11-20)

### Bug Fixes

- **blue_connect**: Handle broken pipe
  ([`256acae`](https://github.com/fhempy/fhempy/commit/256acae7159666f7ae031a63e11a2e4404e4cb6a))

- **fhempy**: Downgrade cryptography due to installation errors with newer version
  ([`7f2f14c`](https://github.com/fhempy/fhempy/commit/7f2f14c7a75feb8b73231dd496c43afcb21e3594))


## v0.1.519 (2022-11-20)

### Chores

- **deps**: Bump cryptography from 37.0.4 to 38.0.3
  ([#104](https://github.com/fhempy/fhempy/pull/104),
  [`e6ffd8e`](https://github.com/fhempy/fhempy/commit/e6ffd8efc14419f7782393565a13532e8411cc4f))

Bumps [cryptography](https://github.com/pyca/cryptography) from 37.0.4 to 38.0.3. - [Release
  notes](https://github.com/pyca/cryptography/releases) -
  [Changelog](https://github.com/pyca/cryptography/blob/main/CHANGELOG.rst) -
  [Commits](https://github.com/pyca/cryptography/compare/37.0.4...38.0.3)

--- updated-dependencies: - dependency-name: cryptography dependency-type: direct:production

...

Signed-off-by: dependabot[bot] <support@github.com>

Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>

### Features

- **meross**: Add state per channel
  ([`ad734d8`](https://github.com/fhempy/fhempy/commit/ad734d8b78b155469b8437eaf5f89a065cf57471))


## v0.1.518 (2022-11-19)

### Bug Fixes

- **fusionsolar**: Finally support v3 auth
  ([`af63a3c`](https://github.com/fhempy/fhempy/commit/af63a3cde738aa49be5d599bcefb0c234734cd0f))


## v0.1.517 (2022-11-19)

### Bug Fixes

- **fusionsolar**: Try again to fix v3 auth
  ([`8e27c6c`](https://github.com/fhempy/fhempy/commit/8e27c6c6e6a9d3ad4bd19d194bc4f436ea63edf2))


## v0.1.516 (2022-11-19)

### Bug Fixes

- **fusionsolar**: Fix region usage
  ([`a90746a`](https://github.com/fhempy/fhempy/commit/a90746ad3d12d02ad3b6c6e1174ef03a00f5b414))


## v0.1.515 (2022-11-19)

### Bug Fixes

- **volvo_software_update**: Fix headers to prevent blocking
  ([`09a7bdf`](https://github.com/fhempy/fhempy/commit/09a7bdf40053dac3b0273602f895bd0b0f9e9c4a))


## v0.1.514 (2022-11-19)


## v0.1.513 (2022-11-19)

### Bug Fixes

- **fusionsolar**: Retry login max 10 times
  ([`4f7c619`](https://github.com/fhempy/fhempy/commit/4f7c61980ed1ba16dd21a28fbdc801dff5312efa))

- **fusionsolar**: Retry login max 10 times
  ([`66076e4`](https://github.com/fhempy/fhempy/commit/66076e4c656f231d282340ce3fdc629e05ec067e))


## v0.1.510 (2022-11-19)

### Bug Fixes

- **fhempy**: Fix DefineFn and some other fixes by @side79
  ([#100](https://github.com/fhempy/fhempy/pull/100),
  [`f896ea4`](https://github.com/fhempy/fhempy/commit/f896ea438888ec32f1198f13a65d328c31161431))

* fix define function

- BindingsIo_Define - remove protypes from BindingsIo_Initialize - Store Fn References as coderefs

* Add workflow for testing fhem module use perl with multi threading support

* added some ignores .gitignore

* update setup-fhem

* add plan to test

don't run tests parallel, because we need fhemweb with port binding

run update controls in separate job

* Create .gitattributes

Set Line endings to crlf for perlModule files.

* changed lineendings

* declare variable from main program

* changed search for existing devspec to devspec2array fn

add variable from main program

* avoid duplicate defines of same device small search improvement

* action: auto update controls

Signed-off-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

* added check for bindingtype

added tests

* Added support for "Python" as Bindingtype

* add python binary to FHEM modules updater controls file

Co-authored-by: github-actions <41898282+github-actions[bot]@users.noreply.github.com>

Co-authored-by: Dominik <dominik.karall@gmail.com>

- **fusionsolar**: Try to implement v3 authentication
  ([`ddb7283`](https://github.com/fhempy/fhempy/commit/ddb72838fe4ece4d5b98e93b5debad87096a2948))


## v0.1.509 (2022-11-12)

### Bug Fixes

- **fhempy**: Fix ble stop_helper
  ([`5e48356`](https://github.com/fhempy/fhempy/commit/5e483568919f90425a14be65b0423a4eafcd3969))

- **fhempy**: Fix innerHTML error
  ([`23c95b8`](https://github.com/fhempy/fhempy/commit/23c95b87bb5c739f6793e15e47f3bf33f09e146c))

### Chores

- Update controls
  ([`1c96321`](https://github.com/fhempy/fhempy/commit/1c963216231324cc2c1d189af828170123e57daa))


## v0.1.508 (2022-10-16)

### Chores

- Update controls
  ([`56e3239`](https://github.com/fhempy/fhempy/commit/56e3239764a424716b50432ee389db62126c1eed))

### Features

- **blue_connect**: Reconnect on BrokenPipeError
  ([`533d218`](https://github.com/fhempy/fhempy/commit/533d21803699f17d257471f89b8e04901e0704c0))

- **fhempy**: Support stop BLE helper to reconnect
  ([`5edf2da`](https://github.com/fhempy/fhempy/commit/5edf2dab63d8ddbe5123d760504e86f928c7aeaf))

- **fusionsolar**: Retry get request if it fails
  ([`975e787`](https://github.com/fhempy/fhempy/commit/975e7872b601a0e4e25bbf04bfab57d3e62d4d48))

- **websitetests**: Add websitetests
  ([`6482aca`](https://github.com/fhempy/fhempy/commit/6482acac6a62d873da1bbc122a47d70b0a33d130))


## v0.1.507 (2022-10-14)

### Bug Fixes

- **ddnss**: Fix connection issues
  ([`bca55e3`](https://github.com/fhempy/fhempy/commit/bca55e372654085c2c91e55d39f8f934ad915238))

### Chores

- Update controls
  ([`d34311f`](https://github.com/fhempy/fhempy/commit/d34311f0807dc0961c9dad09a6d4f48a6cbde28a))

### Features

- **arp_presence**: Add update command
  ([`48ef150`](https://github.com/fhempy/fhempy/commit/48ef150eff0d5fa339788e45de8cbf5f918d5517))

- **websitetests**: Add simple response check
  ([`84ecf90`](https://github.com/fhempy/fhempy/commit/84ecf90fe248a093cb11731dba9f8ced108d530a))


## v0.1.506 (2022-10-11)

### Bug Fixes

- **esphome**: Remove insaller link, it's part of esphome dashboard now
  ([`7657c38`](https://github.com/fhempy/fhempy/commit/7657c3814271a1b30166a96cedce4328910e4385))

- **fhempy**: Fix description
  ([`57cc650`](https://github.com/fhempy/fhempy/commit/57cc65063900db746152f0b4fa0d38b19b8c3abe))

- **fusionsolar**: Fix issues when some values are not reported by fusionsolar api
  ([`9018cb9`](https://github.com/fhempy/fhempy/commit/9018cb937ce2738f1cbc9a33e253764e01282948))

- **kia_hyundai**: Retry login every 2min if it fails
  ([`e5a1005`](https://github.com/fhempy/fhempy/commit/e5a10059707386fbccf223ebfcdaf22b5c7b9ca8))

### Chores

- Update controls
  ([`f81fb9f`](https://github.com/fhempy/fhempy/commit/f81fb9f97e6a09994e7e3fa124fee8c7e3e8a852))

### Features

- **arp_presence**: Check presene based on arp table, works also for iOS devices
  ([`7608dcd`](https://github.com/fhempy/fhempy/commit/7608dcd16bcc46d877973a05176bee5b655ac609))


## v0.1.505 (2022-10-10)

### Bug Fixes

- **tuya**: Fix colour_data
  ([`2dc4f07`](https://github.com/fhempy/fhempy/commit/2dc4f075adbec7fb6eafb25293920d15f0779246))

- **tuya**: Set state on startup only if there is no state reading
  ([`68c7f65`](https://github.com/fhempy/fhempy/commit/68c7f65c2201e85b07b6c8fc594681679304e206))

### Chores

- Update controls
  ([`b246252`](https://github.com/fhempy/fhempy/commit/b246252a19c3600b058336133be4610f9d64d830))


## v0.1.504 (2022-10-09)

### Bug Fixes

- **zigbee2mqtt**: Fix update
  ([`7c4bb66`](https://github.com/fhempy/fhempy/commit/7c4bb663aefc102d911ab1cfdbd535a565a6aadb))

### Chores

- Update controls
  ([`005194e`](https://github.com/fhempy/fhempy/commit/005194e592e3275ce6f242bb39a20e9fcd127cd6))


## v0.1.503 (2022-10-09)

### Bug Fixes

- **esphome**: Update esphome==2022.9.4
  ([`ed2e4d0`](https://github.com/fhempy/fhempy/commit/ed2e4d08bc7ed2b774dc72793c97d3da8bc56211))

- **tuya**: Add dp_ attributes even if they are not detected
  ([`fe295dc`](https://github.com/fhempy/fhempy/commit/fe295dc74c34312244626e621fd73e8171a49e62))

### Chores

- Update controls
  ([`495cbc5`](https://github.com/fhempy/fhempy/commit/495cbc5f43a58bf689a44f3cb00dffcad87b05be))


## v0.1.502 (2022-10-09)

### Bug Fixes

- **fhempy**: Disable events for the moment
  ([`5c6dee0`](https://github.com/fhempy/fhempy/commit/5c6dee08151f2b33e87fa14101915e542ecacc89))

- **fusionsolar**: Retry login if it fails
  ([`de70e9c`](https://github.com/fhempy/fhempy/commit/de70e9c26f00f8c954a30fbeb3ae2bfc1e1a90e8))

- **google_weather**: Add further user agent
  ([`5c8ecaa`](https://github.com/fhempy/fhempy/commit/5c8ecaa4df6fb56c9e30bf17e63af45ea53e5fec))

- **tuya**: Update tinytuya==1.7.1
  ([`d8e2c66`](https://github.com/fhempy/fhempy/commit/d8e2c66c3e8744171360a255dff10b10de526129))

### Chores

- Update controls
  ([`5a745a3`](https://github.com/fhempy/fhempy/commit/5a745a34abb2988a81c92a4d0713c57a5a665897))


## v0.1.501 (2022-10-05)

### Chores

- Update controls
  ([`69baa35`](https://github.com/fhempy/fhempy/commit/69baa35c879489f1e8a8ca27d07024b447199e67))

### Features

- **skodaconnect**: New sensors for Enyaq iV ([#98](https://github.com/fhempy/fhempy/pull/98),
  [`a157ab9`](https://github.com/fhempy/fhempy/commit/a157ab9d24ebcd84eb4efcd5fdb02937a5b93dac))


## v0.1.500 (2022-10-05)

### Bug Fixes

- **kia_hyundai**: Check refresh token before update
  ([`041c732`](https://github.com/fhempy/fhempy/commit/041c732d5ee12977f91c3600592b33db825ad46a))

### Chores

- Update controls
  ([`1e52036`](https://github.com/fhempy/fhempy/commit/1e52036c92d7c5203cc6233159eba9442ebfd07f))


## v0.1.499 (2022-10-05)

### Chores

- Update controls
  ([`72ec615`](https://github.com/fhempy/fhempy/commit/72ec615ca74c6a24b510696857a072f4be82afb2))

### Features

- **tuya**: Support led colours
  ([`852f522`](https://github.com/fhempy/fhempy/commit/852f522533e97c00421ffddfc36595906d48f3b2))


## v0.1.498 (2022-10-04)

### Bug Fixes

- **tuya**: Set tuya state reading to ready when finished initializing
  ([`79c247e`](https://github.com/fhempy/fhempy/commit/79c247e4a133e2f8d974f361c720eccb4804c882))

### Chores

- Update controls
  ([`bd00cda`](https://github.com/fhempy/fhempy/commit/bd00cdaeaf8aa02b6a617b1d7789e2c3bb1220b2))


## v0.1.497 (2022-10-03)

### Bug Fixes

- **fhempy**: Add logging if sending to fhem needs to wait too long
  ([`36f12ec`](https://github.com/fhempy/fhempy/commit/36f12ec66e3972bdb122d8c6426c7ba514b2508a))

- **fhempy**: Disable readme help for the moment due to websocket issues
  ([`30eb51f`](https://github.com/fhempy/fhempy/commit/30eb51f92edb34924c2de62f34a7c51b9d5ba88a))

- **fhempy**: Reinit frames on error
  ([`ccbb284`](https://github.com/fhempy/fhempy/commit/ccbb284035bd03c384b5ab066ada4a914ec6ab66))

### Chores

- Update controls
  ([`1b4c1f0`](https://github.com/fhempy/fhempy/commit/1b4c1f06e1b5e520317641f5404839993355b07c))


## v0.1.496 (2022-10-03)

### Bug Fixes

- **fhempy**: Fix websocket write_limit
  ([`3023385`](https://github.com/fhempy/fhempy/commit/302338574c0c2a6eba329c91df2d51b7e2bc1e2b))

### Chores

- Update controls
  ([`144855a`](https://github.com/fhempy/fhempy/commit/144855a198b2e6c4435e96b210088b7e832f630e))


## v0.1.495 (2022-10-02)

### Bug Fixes

- **fhempy**: Fix some websocket issues
  ([`587d0f0`](https://github.com/fhempy/fhempy/commit/587d0f0f78f7c4ba794a161eb0df19705cdbef75))

### Chores

- Update controls
  ([`b5d17cb`](https://github.com/fhempy/fhempy/commit/b5d17cb35c2ebbe69e919f93c7157c24fe236f49))


## v0.1.494 (2022-10-02)

### Bug Fixes

- **fusionsolar**: Fix to_grid values
  ([`12e57eb`](https://github.com/fhempy/fhempy/commit/12e57eb08afec8088197d44659974b65a778f12c))

### Chores

- Update controls
  ([`79064a9`](https://github.com/fhempy/fhempy/commit/79064a924163180ed1e57f8fc7490eaf626a9ba4))


## v0.1.493 (2022-10-02)

### Bug Fixes

- **tuya**: Fix non-str spec values
  ([`baa5977`](https://github.com/fhempy/fhempy/commit/baa59774279d1e54a1ef4c4e06a8e2993fde917b))

### Chores

- Update controls
  ([`29cf186`](https://github.com/fhempy/fhempy/commit/29cf186222100293e5f91a8d25b6a8259a142c6e))


## v0.1.492 (2022-10-02)

### Bug Fixes

- **kia_hyundai**: Always update readings
  ([`e221894`](https://github.com/fhempy/fhempy/commit/e2218944d2d6231fe35394b84a70e2272ca7133c))

### Chores

- Update controls
  ([`303b57f`](https://github.com/fhempy/fhempy/commit/303b57f7ddd99d22f5cf6df5683af0cf1faa85d3))

### Features

- **kia_hyundai**: Set state readings to online/error
  ([`dd5190d`](https://github.com/fhempy/fhempy/commit/dd5190d946d861dbd97514a07ced6b20b78a298f))


## v0.1.491 (2022-10-02)

### Bug Fixes

- **tuya**: Fix issue with boolean specs
  ([`7b3910f`](https://github.com/fhempy/fhempy/commit/7b3910fe285a300e300bcdd2fdc942ed06ac9fdf))

### Chores

- Update controls
  ([`e2b5a23`](https://github.com/fhempy/fhempy/commit/e2b5a23161d7d204bd9aaf8dde53220ae7574818))


## v0.1.490 (2022-10-01)

### Bug Fixes

- **gree_climate**: Add missing self.device = None
  ([`2a7657f`](https://github.com/fhempy/fhempy/commit/2a7657ff21d2d1f20ed943c726a708fc86e41f26))

### Chores

- Update controls
  ([`d0763bf`](https://github.com/fhempy/fhempy/commit/d0763bf92011f5bccff51544775b167041c80573))


## v0.1.489 (2022-10-01)

### Bug Fixes

- **gree_climate**: Retry connect if first connection attempt fails
  ([`1eee34a`](https://github.com/fhempy/fhempy/commit/1eee34af7fc6bfc06ef6f7c8c440b4afd35643f0))

### Chores

- Update controls
  ([`f6f0b51`](https://github.com/fhempy/fhempy/commit/f6f0b5163fb618da30d79e5481ecb9db734f6b8f))


## v0.1.488 (2022-10-01)

### Bug Fixes

- **fusionsolar**: Better logging on data errors
  ([`adb5902`](https://github.com/fhempy/fhempy/commit/adb590267127e277a6932f01d56be129f56e7e78))

- **websitetests**: Fix reading response_status
  ([`a0371a8`](https://github.com/fhempy/fhempy/commit/a0371a854d12ddeea1b0b087f34fa5035dd2a021))

### Chores

- Update controls
  ([`a3ec896`](https://github.com/fhempy/fhempy/commit/a3ec896ec7ecaed1191ea68215ee442c3f526cc2))

### Features

- **kia_hyundai**: Support update_data command
  ([`7b4876b`](https://github.com/fhempy/fhempy/commit/7b4876bf6f8466d2287b21819a3dda058e9e6a43))

- **kia_hyundai**: Update to latest kia_uvo code
  ([`638a7c8`](https://github.com/fhempy/fhempy/commit/638a7c808d6537e998deace600814e327fbd4a6f))


## v0.1.487 (2022-09-29)

### Bug Fixes

- **blue_connect**: Keep connection active
  ([`88f6f49`](https://github.com/fhempy/fhempy/commit/88f6f491be7d08aa78ad421949fc725931b2a6c1))

- **websitetests**: Support URLs with =
  ([`97a4cce`](https://github.com/fhempy/fhempy/commit/97a4cce3a3b0074d50699516c297a3d2033f76ac))

### Chores

- Update controls
  ([`5021c5f`](https://github.com/fhempy/fhempy/commit/5021c5f8ca691d240de8e948c024b1fffaca2cd1))


## v0.1.486 (2022-09-28)

### Bug Fixes

- **websitetests**: Limit response reading to 5000 characters
  ([`f350798`](https://github.com/fhempy/fhempy/commit/f3507988b4b9776fffde807ef2609313ca79d8a1))

### Chores

- Update controls
  ([`0d90f3f`](https://github.com/fhempy/fhempy/commit/0d90f3f412d98fb9fbb4c6d956dbe6fdc0b42fef))

### Features

- **websitetests**: Small module to test speed of web responses
  ([`48e5c4e`](https://github.com/fhempy/fhempy/commit/48e5c4e8c3d741006b9a49a1e73aa7072f866c7a))


## v0.1.485 (2022-09-28)

### Bug Fixes

- **fhempy**: Fix "continue" response to FHEM
  ([`d63f0dd`](https://github.com/fhempy/fhempy/commit/d63f0dd1517d197ac56ead22007f2b439d304962))

### Chores

- Update controls
  ([`e202dbe`](https://github.com/fhempy/fhempy/commit/e202dbed437b7a9229a80aa2e360a14319b2a839))


## v0.1.484 (2022-09-28)

### Bug Fixes

- **tuya**: Fix translation for enum
  ([`31ddac2`](https://github.com/fhempy/fhempy/commit/31ddac209e2894c8b20809610337e697149d00a9))

### Chores

- Update controls
  ([`a1b08ab`](https://github.com/fhempy/fhempy/commit/a1b08aba7a458fcd83d770ce8b553d25614b65e9))


## v0.1.483 (2022-09-27)

### Bug Fixes

- **tuya**: Fix translation for enums
  ([`348e176`](https://github.com/fhempy/fhempy/commit/348e176c67360efcda6855305901a668f1afe850))

### Chores

- Update controls
  ([`08e68f1`](https://github.com/fhempy/fhempy/commit/08e68f1c2a14f068058dd168d2c9bb0bf22d45c5))


## v0.1.482 (2022-09-27)

### Bug Fixes

- **googlecast**: Update youtube_dl/spotipy
  ([`6d94d69`](https://github.com/fhempy/fhempy/commit/6d94d697e86d2448c45606e096116af274500b67))

- **spotify**: Update spotipy lib
  ([`bbd9ae8`](https://github.com/fhempy/fhempy/commit/bbd9ae82c8366e37792cab4e9c432d05d990c304))

### Chores

- Add comment
  ([`ecb6074`](https://github.com/fhempy/fhempy/commit/ecb60748433d00bc5a937feae362301d805385c3))

- Update controls
  ([`f4f7cc5`](https://github.com/fhempy/fhempy/commit/f4f7cc5c2f8c8ac49b427d9bba4a0e739d0874a7))


## v0.1.481 (2022-09-27)

### Bug Fixes

- **tuya**: Use online reading for online/offline state
  ([`dd75bf3`](https://github.com/fhempy/fhempy/commit/dd75bf33a4e9bb9986ffe6009cde25d3e0d974c4))

### Chores

- Update controls
  ([`f4ea7ba`](https://github.com/fhempy/fhempy/commit/f4ea7baa6c0d974fd5a8a759fd5243870efcdfe6))

### Features

- **tuya**: Add translation for kettle state
  ([`eafac0c`](https://github.com/fhempy/fhempy/commit/eafac0c06c4ff3e9a17decd2f4c3b9c52edd1596))


## v0.1.480 (2022-09-27)

### Bug Fixes

- **blue_connect**: Keep BLE connection
  ([`7e89afd`](https://github.com/fhempy/fhempy/commit/7e89afd0f47132ed462e7e6d7c28b29b59106a92))

- **fhempy**: Support ws msgs up to 10MiB
  ([`87bfd3e`](https://github.com/fhempy/fhempy/commit/87bfd3e8baf6a6974ce6fe3caec617d7726877da))

### Chores

- Remove space at end of line
  ([`a3d9ec3`](https://github.com/fhempy/fhempy/commit/a3d9ec39d54f3ad89c73d6c1e6322b853625b320))

- Update controls
  ([`9bbeb67`](https://github.com/fhempy/fhempy/commit/9bbeb67e377bc4b5edf5d5c3e4d4d8f442b76737))


## v0.1.479 (2022-09-26)

### Bug Fixes

- **fhempy**: Better connection closed handling
  ([`c59119f`](https://github.com/fhempy/fhempy/commit/c59119fec1dc26963898c93d2e9e7ee221b32c2e))

- **fhempy**: Make DevIo_IsOpen call more clear
  ([`2216284`](https://github.com/fhempy/fhempy/commit/2216284cfed0159cf991ebd06fab4d391e00b6ae))

### Chores

- Update controls
  ([`cc5bbc9`](https://github.com/fhempy/fhempy/commit/cc5bbc97dd6df61e9b27b78918d02ae8e557814a))


## v0.1.478 (2022-09-26)

### Bug Fixes

- **fhempy**: Fix asyncio warnings for WebSocketServerProtocol.handler()
  ([`cf11e97`](https://github.com/fhempy/fhempy/commit/cf11e97054c43d701ad9a864e834540ab6236ff7))

### Chores

- Update controls
  ([`89339e4`](https://github.com/fhempy/fhempy/commit/89339e45441a3c1eb35b6bc0e2d7f12867a124d8))


## v0.1.477 (2022-09-25)

### Bug Fixes

- **blue_connect**: Try to connect 10 times every 10s on failure
  ([`2571ab1`](https://github.com/fhempy/fhempy/commit/2571ab175d6eb29814ebc4bbadbdab7aa1acd2b0))

- **fhempy**: Improve log message
  ([`47598df`](https://github.com/fhempy/fhempy/commit/47598df0563c069983c73b5543280df2610d9c4f))

- **google_weather**: Use several user agent strings
  ([`7b0730c`](https://github.com/fhempy/fhempy/commit/7b0730c93ecff146a0df39d0a46c201e1303fef0))

- **tuya**: Do not rais exception on CancelledError
  ([`f9fe2f9`](https://github.com/fhempy/fhempy/commit/f9fe2f9a61c87d872c20a05254cc57f34489d937))

### Chores

- Update controls
  ([`3fac186`](https://github.com/fhempy/fhempy/commit/3fac186c2a97679417ec10a14db5dedc0dc500ac))

- **tuya**: Add reference comment
  ([`65a24dd`](https://github.com/fhempy/fhempy/commit/65a24dd1fee9df94107fff390796a8dbfc2388fc))

### Features

- **fhempy**: Add healthcheck possibility
  ([`11e2ef8`](https://github.com/fhempy/fhempy/commit/11e2ef8b700e5be56d0014bfb328c94948e3378f))


## v0.1.476 (2022-09-24)

### Chores

- Update controls
  ([`56c5862`](https://github.com/fhempy/fhempy/commit/56c5862bcb5fe627f23dab9d139974dc390d8707))

### Features

- **meross**: Support thermostat
  ([`842ad75`](https://github.com/fhempy/fhempy/commit/842ad750590a47b3a518b4c7e3f8d939af79f60b))


## v0.1.475 (2022-09-24)

### Bug Fixes

- **fhempy**: Fix max_payload_size websocket issues, add state info on first define
  ([`896ed11`](https://github.com/fhempy/fhempy/commit/896ed11ed34b1d6aed8db3522f06a5684c4937e0))

### Chores

- Update controls
  ([`2336ce3`](https://github.com/fhempy/fhempy/commit/2336ce3c0d9901a90a44d42639d1001ae2a4e752))


## v0.1.474 (2022-09-24)

### Bug Fixes

- **fhempy**: Recommend Python 3.8 or higher
  ([`1d44b53`](https://github.com/fhempy/fhempy/commit/1d44b538e79a2f01cca0e5ec96f66cc9ebe18aeb))

- **tuya**: Fix values wrong format
  ([`8c44946`](https://github.com/fhempy/fhempy/commit/8c44946b1aafbf7ffb96183794a4d0a4d8d9082d))

### Chores

- Update controls
  ([`0f77aa9`](https://github.com/fhempy/fhempy/commit/0f77aa9fdde712339b61c331ec261b27064d064c))


## v0.1.473 (2022-09-21)

### Bug Fixes

- **fhempy**: Better log when advertising fhempy on local network
  ([`bdff568`](https://github.com/fhempy/fhempy/commit/bdff5686eb9402e18c74aa733dba9fe7ee8021ed))

- **tuya**: Fix readings for local mapping
  ([`5f557cc`](https://github.com/fhempy/fhempy/commit/5f557cc3a453be89103707487cc2d667a459ace8))

- **zigbee2mqtt**: Start z2m after update
  ([`f6687aa`](https://github.com/fhempy/fhempy/commit/f6687aa7a566b748469d88d4e62fbbbc42a4ee55))

### Chores

- Update controls
  ([`2ac2376`](https://github.com/fhempy/fhempy/commit/2ac2376f07da75b55bc57ea11635fa573d4e38a3))

### Features

- **tuya**: Support productid utzgmksz7zj66als
  ([`af599ff`](https://github.com/fhempy/fhempy/commit/af599ffa664085f34ce29aeb86195763f6d7e840))


## v0.1.472 (2022-09-20)

### Bug Fixes

- **gfprobt**: Fix circular import
  ([`5b4670b`](https://github.com/fhempy/fhempy/commit/5b4670b7a06c1ff14f651eb0f1c142fceb3e6188))

### Chores

- Update controls
  ([`7ce24de`](https://github.com/fhempy/fhempy/commit/7ce24defb462e3a3b81b4513235dff3996ddfa6c))


## v0.1.471 (2022-09-20)

### Bug Fixes

- **blue_connect**: Do not round battery reading
  ([`30cf035`](https://github.com/fhempy/fhempy/commit/30cf03544c4b10060ac90a1db1c4f3da1ff217c1))

### Chores

- Update controls
  ([`f8f1d52`](https://github.com/fhempy/fhempy/commit/f8f1d52d37bea675f8856f0d3818e5cd22316080))


## v0.1.470 (2022-09-20)

### Bug Fixes

- **blue_connect**: Do not round battery reading
  ([`b7a5ccb`](https://github.com/fhempy/fhempy/commit/b7a5ccb3ef1d4043dea4d0c3f753a8ed713296d2))

### Chores

- Update controls
  ([`099db5d`](https://github.com/fhempy/fhempy/commit/099db5daea1f5916db53ff7fa77c38ed356f5ba3))


## v0.1.469 (2022-09-20)

### Bug Fixes

- **blue_connect**: Set readings 0 on errors
  ([`7d8d27c`](https://github.com/fhempy/fhempy/commit/7d8d27ccfd929b120e717b61176db9485f0ca496))

### Chores

- Update controls
  ([`d23d3b6`](https://github.com/fhempy/fhempy/commit/d23d3b674e62ca8706734c87689e5cdd046fef58))

### Features

- **blue_connect**: Support battery
  ([`f8d1360`](https://github.com/fhempy/fhempy/commit/f8d13603662a53ef6b19bf24fd0080c47c2a00ef))


## v0.1.468 (2022-09-19)

### Chores

- Update controls
  ([`ca03d1b`](https://github.com/fhempy/fhempy/commit/ca03d1b46cf9b38c972033b395cf9b977035bbe5))

### Features

- **blue_connect**: Add raw data reading
  ([`2d6b32c`](https://github.com/fhempy/fhempy/commit/2d6b32cee3dcc735baf68b2f047c1ce4510b2389))


## v0.1.467 (2022-09-18)

### Bug Fixes

- **blue_connect**: Fix retry
  ([`14e29d8`](https://github.com/fhempy/fhempy/commit/14e29d8fccaf97b4ea55ae9ab9bcc349a324aadd))

### Chores

- Update controls
  ([`96fa113`](https://github.com/fhempy/fhempy/commit/96fa1138b030de2ceb86e89b57978249947a0217))


## v0.1.466 (2022-09-18)

### Chores

- Update controls
  ([`d69903c`](https://github.com/fhempy/fhempy/commit/d69903c0cead55542386412bcb88670ce5865934))

### Features

- **esphome**: Update to 2022.8.3
  ([`eb93ae9`](https://github.com/fhempy/fhempy/commit/eb93ae95cf9451fbb239f73ea399f5e70ec734f7))


## v0.1.465 (2022-09-18)

### Chores

- Update controls
  ([`a4a3029`](https://github.com/fhempy/fhempy/commit/a4a30296dfafd9297b397913ba06cb7daf0d2a7c))

### Features

- **blue_connect**: Add state reading and ph/orp_state reading
  ([`fd682b8`](https://github.com/fhempy/fhempy/commit/fd682b865d40ccba5073120e528b6e91990cf2b3))


## v0.1.464 (2022-09-18)

### Bug Fixes

- **blue_connect**: Fix blue connect
  ([`63a0356`](https://github.com/fhempy/fhempy/commit/63a0356e36b242dad06c52cfca7f95a982d4aae2))

### Chores

- Update controls
  ([`9c08819`](https://github.com/fhempy/fhempy/commit/9c08819747f7f39eddb536704d3b5156290b7c6d))


## v0.1.463 (2022-09-16)

### Bug Fixes

- **blue_connect**: Add retries
  ([`49a8833`](https://github.com/fhempy/fhempy/commit/49a88330c07754631c990d8b86c74f111629cdcc))

### Chores

- Update controls
  ([`53761e6`](https://github.com/fhempy/fhempy/commit/53761e6097dc5ebd2c508a42a96579d3a5b4304d))

### Features

- **blue_connect**: Initial version
  ([`fa0b3fd`](https://github.com/fhempy/fhempy/commit/fa0b3fd6a156bffab9a740d7016a5e167780c5e8))

- **fhempy**: Force version update
  ([`4ac7a31`](https://github.com/fhempy/fhempy/commit/4ac7a31dd5cf792d9ede472928b4c7f2a1d447a4))


## v0.1.462 (2022-09-12)

### Bug Fixes

- **fhempy**: Fix docker installation?
  ([`31417aa`](https://github.com/fhempy/fhempy/commit/31417aa12d2dc4fa8ce71c069c0ca5064a14e433))

### Chores

- Update controls
  ([`f600f2a`](https://github.com/fhempy/fhempy/commit/f600f2ab9e9e9f75b0823186dc9e6e2d09f580da))


## v0.1.461 (2022-09-09)

### Bug Fixes

- **github_backup**: Only update file if sha1 sum changes
  ([`3cc7b7a`](https://github.com/fhempy/fhempy/commit/3cc7b7a2e9c68500ea556f5c51ea39aea134640c))

- **kia_hyundai**: Add pytz dependency
  ([`21eac89`](https://github.com/fhempy/fhempy/commit/21eac89b19f46af95e772b4925873cd78d813639))

### Chores

- Update controls
  ([`5b8649d`](https://github.com/fhempy/fhempy/commit/5b8649d733fed33e707ae1703630c3fc9b076d1b))


## v0.1.460 (2022-09-09)

### Bug Fixes

- **kia_hyundai**: Fix name of dateutil
  ([`ad28c6b`](https://github.com/fhempy/fhempy/commit/ad28c6bd7195fe5c3c8a24fe0f62d954f933c166))

### Chores

- Update controls
  ([`c7a47ef`](https://github.com/fhempy/fhempy/commit/c7a47ef6b2ed38b41847e3228962ce841c10ae50))


## v0.1.459 (2022-09-09)

### Bug Fixes

- **kia_hyundai**: Add dateutil
  ([`da3d112`](https://github.com/fhempy/fhempy/commit/da3d1125d4da5963024b32a5fc3fb8ded5f88171))

### Chores

- Update controls
  ([`26b1ad7`](https://github.com/fhempy/fhempy/commit/26b1ad7a8b82007b831a9be5bb9e4604c2b986f1))


## v0.1.458 (2022-09-08)

### Bug Fixes

- **skodaconnect**: Update Base Lib ([#88](https://github.com/fhempy/fhempy/pull/88),
  [`b2d2c8f`](https://github.com/fhempy/fhempy/commit/b2d2c8f14676cd3ab12374ef6981cd57942faa16))

### Chores

- Update controls
  ([`6aa59b9`](https://github.com/fhempy/fhempy/commit/6aa59b9abd03a34a70fe6ac503992e859422ab3d))

### Features

- **github_backup**: Improve commit message
  ([`dfb29ed`](https://github.com/fhempy/fhempy/commit/dfb29ed138ad4631e907c20c7a88af47c9ce1eb2))


## v0.1.457 (2022-09-06)

### Bug Fixes

- **fhempy**: Fix memory leak
  ([`45f8909`](https://github.com/fhempy/fhempy/commit/45f89092b95a7335322897f8d832970a875d9646))

### Chores

- Update controls
  ([`15f7b4d`](https://github.com/fhempy/fhempy/commit/15f7b4d78fc14863c64d4dce7198f2eb3cc6a200))


## v0.1.456 (2022-09-05)

### Bug Fixes

- **tuya**: Fix json loads
  ([`5037a89`](https://github.com/fhempy/fhempy/commit/5037a89b300e2220c2a01b398101f345838c8552))

### Chores

- Update controls
  ([`24a1c91`](https://github.com/fhempy/fhempy/commit/24a1c91c4edc68bb2e04ddb4dfad9c04e240efed))


## v0.1.455 (2022-09-05)

### Bug Fixes

- **tuya**: Fix translation again
  ([`754061d`](https://github.com/fhempy/fhempy/commit/754061dbd2ee2eba7c46eb4b0df13a38085077ed))

### Chores

- Fix newline
  ([`ad6d16b`](https://github.com/fhempy/fhempy/commit/ad6d16b64a098d05b97467418d56629f572c7949))

- Update controls
  ([`707ce01`](https://github.com/fhempy/fhempy/commit/707ce016d09b449016e8af00a19089c9c95b2e5a))


## v0.1.454 (2022-09-05)

### Chores

- Update controls
  ([`6fabe66`](https://github.com/fhempy/fhempy/commit/6fabe668bea945c8956842460d2d93623307e5bf))

### Features

- **skodaconnect**: Update base lib
  ([`811efce`](https://github.com/fhempy/fhempy/commit/811efce3ff4e6c906b3b9de05c6beae4edd6ec55))


## v0.1.453 (2022-09-05)

### Bug Fixes

- **tuya**: Fix translation error for local devices
  ([`7fd5dcb`](https://github.com/fhempy/fhempy/commit/7fd5dcbca46f47f852dbeaae4122ad33356a527f))

### Chores

- Update controls
  ([`1aa007b`](https://github.com/fhempy/fhempy/commit/1aa007b913a8eabb698a275d5017190fcfb02a7c))


## v0.1.452 (2022-09-05)

### Bug Fixes

- **tuya**: Fix set translation
  ([`6aac36d`](https://github.com/fhempy/fhempy/commit/6aac36d1fb1cea1a11d6bb5128e15dbcdaefa779))

### Chores

- Update controls
  ([`ebc36f2`](https://github.com/fhempy/fhempy/commit/ebc36f2c61a56633572458f24ec8836df1381be2))


## v0.1.451 (2022-09-04)

### Chores

- Update controls
  ([`3c44579`](https://github.com/fhempy/fhempy/commit/3c4457970c5c517f5c55cf853205484ac0c63adc))

### Features

- **tuya**: Support translation in mappings
  ([`2875c31`](https://github.com/fhempy/fhempy/commit/2875c31507712241f14e64af6da3d4aee499d85e))


## v0.1.450 (2022-09-04)

### Bug Fixes

- **fusionsolar**: Fix pv string current reading
  ([`1e94c42`](https://github.com/fhempy/fhempy/commit/1e94c428b7dcafdaea057d6a0f139530fecfc276))

- **github_backup**: Fix sha compare
  ([`96a7c07`](https://github.com/fhempy/fhempy/commit/96a7c072f0146bbe1bba3e3a859038a12734f10e))

### Chores

- Update controls
  ([`8b01ded`](https://github.com/fhempy/fhempy/commit/8b01dedc5e1f1eb5b3841edd8ba4b0490b3e3030))


## v0.1.449 (2022-09-03)

### Chores

- Update controls
  ([`42a17ae`](https://github.com/fhempy/fhempy/commit/42a17ae5fb7de8ee52a8dc7db1b41a93a5fec3da))

### Features

- **tuya**: Add kettle support
  ([`92d5a09`](https://github.com/fhempy/fhempy/commit/92d5a09428946a43a957fd982d2ca1457973db87))


## v0.1.448 (2022-09-03)

### Chores

- Update controls
  ([`1e1243a`](https://github.com/fhempy/fhempy/commit/1e1243aacb7c88402c240e7df42a60b57b44faad))

### Features

- **fusionsolar**: Add string voltage/current
  ([`f7d4b3d`](https://github.com/fhempy/fhempy/commit/f7d4b3da7703d460b45ec5403ddb8eb6b12dba8f))


## v0.1.447 (2022-09-02)

### Bug Fixes

- **fhempy**: Support function_param also without function parameter in set_conf
  ([`2c5bb67`](https://github.com/fhempy/fhempy/commit/2c5bb670b97721fb9b1a3093334d8d5b0e5fa8a3))

### Chores

- Update controls
  ([`272493c`](https://github.com/fhempy/fhempy/commit/272493c260d729b93535eb84d5b72e65160dc58d))

### Features

- **fusionsolar**: Correct ratio values when battery is used
  ([`6d190ba`](https://github.com/fhempy/fhempy/commit/6d190bad0579d4382fe09f70d3064a0088b6630a))


## v0.1.446 (2022-09-01)

### Bug Fixes

- **meross**: Fix on/off
  ([`fe931dc`](https://github.com/fhempy/fhempy/commit/fe931dca53ae4a520d3e617cae53103c328c98ca))

### Chores

- Update controls
  ([`0477245`](https://github.com/fhempy/fhempy/commit/047724535fe45befed2bc1566e08fade25e8b98c))


## v0.1.445 (2022-08-31)

### Bug Fixes

- **meross**: Fix channel handling again
  ([`c48c59e`](https://github.com/fhempy/fhempy/commit/c48c59efb130598dc2cf29b35edfc09adb2e3cf9))

### Chores

- Update controls
  ([`f530782`](https://github.com/fhempy/fhempy/commit/f53078270c43b3862fa0e5b3175cb54c36b193b6))


## v0.1.444 (2022-08-30)

### Bug Fixes

- **meross**: Fix channel support
  ([`a94020d`](https://github.com/fhempy/fhempy/commit/a94020db5358c84640297f6548dc02957ee705f9))

### Chores

- Disable Python 3.10 tests
  ([`4886469`](https://github.com/fhempy/fhempy/commit/4886469bc776e0b5c6f47214afdec9642e5c8da0))

- Update controls
  ([`46dc137`](https://github.com/fhempy/fhempy/commit/46dc137636271896c828a1e2d95dcf230b22e5ec))


## v0.1.443 (2022-08-29)

### Chores

- Update controls
  ([`345e90b`](https://github.com/fhempy/fhempy/commit/345e90bf15357592a4ed8b292eb4cbd84310e6c0))

### Features

- **fhempy**: Report error when fhempy takes longer than 5s to send back answer to fhem
  ([`9825a67`](https://github.com/fhempy/fhempy/commit/9825a67608b33d2108295c23a7c026a748f8b1e8))


## v0.1.442 (2022-08-28)

### Chores

- Update controls
  ([`9f59743`](https://github.com/fhempy/fhempy/commit/9f5974324049dd99b36620cdd378177ab47d9eda))

### Features

- **meross**: Support channels
  ([`7c89512`](https://github.com/fhempy/fhempy/commit/7c89512d10636da3f7e3f521120e31d6b6258828))


## v0.1.441 (2022-08-24)

### Bug Fixes

- **tuya**: Fix use API_KEY and API_SECRET reading
  ([`ad8db6c`](https://github.com/fhempy/fhempy/commit/ad8db6c5d34087c2ad10e3468f77f50b022ef5c6))

### Chores

- Update controls
  ([`20b8a76`](https://github.com/fhempy/fhempy/commit/20b8a765e7eacde77cbb03a9dd4b17d48b8cfe87))


## v0.1.440 (2022-08-22)

### Chores

- Update controls
  ([`de12c70`](https://github.com/fhempy/fhempy/commit/de12c7021bd38d3888dd58a408af8d8766927af4))

### Features

- **fhempy**: Support time format in set/attr
  ([`ecc84a3`](https://github.com/fhempy/fhempy/commit/ecc84a303d35afc1edcc636c071f8e6867106491))

- **github_backup**: New attr backup_time, support directories
  ([`2e26689`](https://github.com/fhempy/fhempy/commit/2e266895281081be544fe81ab5c8a2799e1d3d91))


## v0.1.439 (2022-08-21)

### Chores

- Update controls
  ([`d87824a`](https://github.com/fhempy/fhempy/commit/d87824a73c8a31eaa827faeb23280f0bcee2433b))

### Features

- **github_backup**: Support binary files
  ([`c94bb7f`](https://github.com/fhempy/fhempy/commit/c94bb7fbd1ad1e1a6f046a67a038de917b92ab37))


## v0.1.438 (2022-08-21)

### Bug Fixes

- **github_backup**: Fix do_backup call
  ([`0a83c07`](https://github.com/fhempy/fhempy/commit/0a83c070aa99353543d17448978ce7923904e1c0))

### Chores

- Update controls
  ([`23a8dfb`](https://github.com/fhempy/fhempy/commit/23a8dfb83109c021ca24f866aa8a871f97bb7741))


## v0.1.437 (2022-08-21)

### Bug Fixes

- **github_backup**: Fix set backup_now
  ([`e28e7af`](https://github.com/fhempy/fhempy/commit/e28e7afb8523ba6533b20afd3eca9ab54c5719a2))

### Chores

- Update controls
  ([`6f9ed08`](https://github.com/fhempy/fhempy/commit/6f9ed082224df57356fec01b267bd8574fd68a75))


## v0.1.436 (2022-08-21)

### Chores

- Update controls
  ([`3c4eb06`](https://github.com/fhempy/fhempy/commit/3c4eb06d7e5e87564ae71c1da82f57c4aa00313e))

### Features

- **github_backup**: New github_backup module
  ([`6bff115`](https://github.com/fhempy/fhempy/commit/6bff115b9825aeecad6eab2af0ddf9eb0a192a83))


## v0.1.435 (2022-08-20)

### Bug Fixes

- **fhempy**: Fix log level which caused delays
  ([`0b26f20`](https://github.com/fhempy/fhempy/commit/0b26f209e275e51834ffb7e55d6ea30e02635f2d))

### Chores

- Update controls
  ([`6a9b3b2`](https://github.com/fhempy/fhempy/commit/6a9b3b21654f4791c1ab82346376b08c01de38be))

### Features

- **ddnssde**: Add ddnssde
  ([`2c706ab`](https://github.com/fhempy/fhempy/commit/2c706ab5ecd73db20f110e0b472dcfa76245aefd))


## v0.1.434 (2022-08-20)

### Bug Fixes

- **object_detection**: Fix import
  ([`a815b68`](https://github.com/fhempy/fhempy/commit/a815b6854e6ebffe04d1c8017d24cdba28d5ec18))

### Chores

- Update controls
  ([`cf6185d`](https://github.com/fhempy/fhempy/commit/cf6185d9715f3266457a27615e29402ece8c75b2))


## v0.1.433 (2022-08-20)

### Bug Fixes

- **object_detection**: Fix import
  ([`7fc674e`](https://github.com/fhempy/fhempy/commit/7fc674e55a44302d3060e9f85d24ebdc91903c62))

### Chores

- Update controls
  ([`d55ced9`](https://github.com/fhempy/fhempy/commit/d55ced92f7a3e3ed6b2ac6f636114d46ce0ebaa9))


## v0.1.432 (2022-08-20)

### Bug Fixes

- **ddnssde**: Fix ip_check_interval attr
  ([`5ebca91`](https://github.com/fhempy/fhempy/commit/5ebca91b068b857a1d0da5f5a47fdc562c513e6b))

### Chores

- Update controls
  ([`109e94d`](https://github.com/fhempy/fhempy/commit/109e94d62afe226f6bba0039b3ae3f28980d00e7))


## v0.1.431 (2022-08-20)

### Bug Fixes

- **object_detection**: Update opencv lib
  ([`192f91d`](https://github.com/fhempy/fhempy/commit/192f91dd70f3396be52f3ad3627bc8b9187ff7f9))

- **object_detection**: Update tflite-runtime
  ([`b2f5880`](https://github.com/fhempy/fhempy/commit/b2f588005d9257a1252bdadcfdef9591105a9aa7))

### Chores

- Update controls
  ([`5c67d07`](https://github.com/fhempy/fhempy/commit/5c67d073fcd8e8c0f0986750d359888ab7e2954d))


## v0.1.430 (2022-08-20)

### Bug Fixes

- **geizhals**: Add missing dependency
  ([`1bab5a8`](https://github.com/fhempy/fhempy/commit/1bab5a8c0cc77d00545ccd5f70001d4bfd9a3999))

### Chores

- Update controls
  ([`ad76a82`](https://github.com/fhempy/fhempy/commit/ad76a8277e3e86513c39d727845b06f0b62d6cce))


## v0.1.429 (2022-08-20)

### Chores

- Add python 3.10
  ([`55b06df`](https://github.com/fhempy/fhempy/commit/55b06df3b55d3050234147878a9a4a0d525eaa79))

- Code style fixes
  ([`81f7b41`](https://github.com/fhempy/fhempy/commit/81f7b41450ccd65da2c7c8960e4ed1244b142da4))

- Fix python version
  ([`8df0f0a`](https://github.com/fhempy/fhempy/commit/8df0f0a36e4699ca4baaaf58510f4bf2cb0b0fa8))

- Fix tests
  ([`194f77f`](https://github.com/fhempy/fhempy/commit/194f77f3e83ee561ef345922d72c4c64ca662c2c))

- Update controls
  ([`1ed4b8f`](https://github.com/fhempy/fhempy/commit/1ed4b8f674391f8cf993d480f58ea966c023b245))

- Update setup-python to v4
  ([`7fe9f74`](https://github.com/fhempy/fhempy/commit/7fe9f74821b319dcdee6fd0d6e729f8967a34025))


## v0.1.428 (2022-08-20)

### Chores

- Update controls
  ([`012d3df`](https://github.com/fhempy/fhempy/commit/012d3dfb1a0ad90c4d1cecd065b98fd7a9e7af8f))


## v0.1.427 (2022-08-20)

### Chores

- Run tests on ubuntu-22.04
  ([`77bb85d`](https://github.com/fhempy/fhempy/commit/77bb85d9eca8e6d1a619cff5f963a9cc95c8da6c))

- Update controls
  ([`a9ffa57`](https://github.com/fhempy/fhempy/commit/a9ffa579da3d0e81a533fc1adb1c8688956faad1))


## v0.1.426 (2022-08-20)

### Chores

- Run tests on ubuntu 22.04
  ([`0ab5657`](https://github.com/fhempy/fhempy/commit/0ab5657ac69bbb20310dd0a5785832deef91ae85))

- Update controls
  ([`942db87`](https://github.com/fhempy/fhempy/commit/942db878bf1750894ded596ec8bd18cc4f265738))


## v0.1.425 (2022-08-20)

### Chores

- Update controls
  ([`f03ec5e`](https://github.com/fhempy/fhempy/commit/f03ec5e9932f749be6a906efb08233f8c49e17e0))

### Features

- **ddnssde**: Add ddnss.de IP updater
  ([`5ec7e04`](https://github.com/fhempy/fhempy/commit/5ec7e0413af4aae2bc8e777ff86a5c3cc2fe81f8))


## v0.1.424 (2022-08-13)

### Bug Fixes

- **fhempy**: Fix restart
  ([`4f7d452`](https://github.com/fhempy/fhempy/commit/4f7d45216fb967a69215d3b9ea20b0b9dcb62e69))

### Chores

- Update controls
  ([`bc288e1`](https://github.com/fhempy/fhempy/commit/bc288e1243dc778cc9f241d5c3ba61d8de82d0c2))


## v0.1.423 (2022-08-13)

### Bug Fixes

- **fhempy**: Stop sending msgs on shutdown
  ([`f1c9041`](https://github.com/fhempy/fhempy/commit/f1c90415e1af54b9dc07ed2ea303464f1abbf555))

### Chores

- Update controls
  ([`c37afab`](https://github.com/fhempy/fhempy/commit/c37afab7ccea45747dd75ee53ed410a02eef3000))


## v0.1.422 (2022-08-13)

### Bug Fixes

- **fhempy**: Handle close frame
  ([`d8e5b44`](https://github.com/fhempy/fhempy/commit/d8e5b44e5a37dce52d1ae531bf8f289637e7a00b))

### Chores

- Update controls
  ([`52f3b54`](https://github.com/fhempy/fhempy/commit/52f3b54221c64cd1df6f0bd8c4fc28bd06a9c3ac))


## v0.1.421 (2022-08-13)

### Bug Fixes

- **fhempy**: Fix long running set on define
  ([`24f99f8`](https://github.com/fhempy/fhempy/commit/24f99f8a21bc38e0dab396f816d40dc650a46b01))

### Chores

- Update controls
  ([`8ce1297`](https://github.com/fhempy/fhempy/commit/8ce12971b518ed00319b108c5437e7dc24e7255d))


## v0.1.420 (2022-08-13)

### Bug Fixes

- **fhempy**: Add more details to readme
  ([`402735e`](https://github.com/fhempy/fhempy/commit/402735ec9274ecfd756eeecfc225dc705b3b8342))

### Chores

- Update controls
  ([`70d4a31`](https://github.com/fhempy/fhempy/commit/70d4a315955ffad134b379406a68970600b7dfe2))


## v0.1.419 (2022-08-13)

### Bug Fixes

- **fhempy**: Logging seems to block fhempy
  ([`15872ee`](https://github.com/fhempy/fhempy/commit/15872eef3e5a3166d6d2c6982cab14cfc317a04e))

### Chores

- Update controls
  ([`0c7f81d`](https://github.com/fhempy/fhempy/commit/0c7f81d3c9a475d3b22bbc5b35bec79a866c7fb8))


## v0.1.418 (2022-08-13)

### Bug Fixes

- **fhempy**: Reduce timeout, fix hangup
  ([`f90b516`](https://github.com/fhempy/fhempy/commit/f90b5165d7157558024fbced8459b4e908fc7fae))

### Chores

- Update controls
  ([`6dee8e2`](https://github.com/fhempy/fhempy/commit/6dee8e29ed8e67216edca46c48cfd1686fbc433b))

### Features

- **fhempy**: Add long running log again
  ([`69ab9bc`](https://github.com/fhempy/fhempy/commit/69ab9bcb4c02f7fc5566a5dbdb7779c1d423b0e1))


## v0.1.417 (2022-08-13)

### Bug Fixes

- **fhempy**: Fix hang on startup
  ([`d943ddd`](https://github.com/fhempy/fhempy/commit/d943ddd2ebf2fb542a06ba124a5ce409e841a17e))

### Chores

- Update controls
  ([`9f89cdf`](https://github.com/fhempy/fhempy/commit/9f89cdfb72f5077978902523f9ce2a7134f1244c))


## v0.1.416 (2022-08-13)

### Chores

- Update controls
  ([`5302d10`](https://github.com/fhempy/fhempy/commit/5302d103fd9af44c04b4848520b5ec1646625bec))

### Features

- **fhempy**: Log error when fhempy takes over 100ms to reply to fhem
  ([`0649ec7`](https://github.com/fhempy/fhempy/commit/0649ec7c392da8b90dc5acecb8db864453fa4dd9))


## v0.1.415 (2022-08-13)

### Bug Fixes

- **xiaomi_tokens**: Fix logging
  ([`2859f1f`](https://github.com/fhempy/fhempy/commit/2859f1f0ac0c966401e21d3b482333d3975301d6))

### Chores

- Update controls
  ([`bed7c16`](https://github.com/fhempy/fhempy/commit/bed7c167b7e7b62bf8f2a1dfaf460ccd9eff5ca0))

### Features

- **fhempy**: Log error if fhem took longer than 200ms to handle cmd
  ([`2767776`](https://github.com/fhempy/fhempy/commit/27677769cb7372055ebdff5255771ca31203fad5))


## v0.1.414 (2022-08-13)

### Chores

- Update controls
  ([`852eb95`](https://github.com/fhempy/fhempy/commit/852eb9564e87ed35716a35bb151a2aa09e8187a3))


## v0.1.413 (2022-08-13)

### Bug Fixes

- **fhempy**: Better error handling for fhempy connection
  ([`a1fb108`](https://github.com/fhempy/fhempy/commit/a1fb10858b348f57fc6748af8e25ffc3b6444b53))

### Chores

- Touch BindingsIo insead of PythonModule
  ([`362c19f`](https://github.com/fhempy/fhempy/commit/362c19f3903c0481a7f93b1272f05cd133da9fb3))

- Update controls
  ([`21fae0a`](https://github.com/fhempy/fhempy/commit/21fae0a732e2e0fb27a26592f9662f3fdebde5a5))


## v0.1.412 (2022-08-13)

### Bug Fixes

- **fhempy**: Better error handling
  ([`9331279`](https://github.com/fhempy/fhempy/commit/933127998e0f1c1ca69ff0d647f18631e786fb2e))

- **fhempy**: Deactivate MOV for controls file
  ([`4bb248b`](https://github.com/fhempy/fhempy/commit/4bb248bac3e7956dbefa7667d9403f4d788d75ca))

### Chores

- Update controls
  ([`085a329`](https://github.com/fhempy/fhempy/commit/085a329f6afd09b58a532a59394e55f5adb65bdb))

### Features

- **fhempy**: Add fhem log entry on update
  ([`dc89f94`](https://github.com/fhempy/fhempy/commit/dc89f9428dec62ab6d49a9ef002fa25dc995d63f))


## v0.1.411 (2022-08-12)

### Bug Fixes

- **fhempy**: Fix continue in some cases and fix devStateIcon
  ([`5c98ef5`](https://github.com/fhempy/fhempy/commit/5c98ef5c987c5076debf5324bd26f9ba4bb1e310))

- **fhempy**: Set devio log level to 5
  ([`f5d9492`](https://github.com/fhempy/fhempy/commit/f5d94928e67a54c68c6348509505feb1b34ee9f9))

- **fhempy**: Skip non-utf8 messages
  ([`c1abfd1`](https://github.com/fhempy/fhempy/commit/c1abfd1662af378e15c70e753fdbaf4b79336e4b))

### Chores

- Update controls
  ([`d7b3ab4`](https://github.com/fhempy/fhempy/commit/d7b3ab4bde4ace997a136c18e99dcd08404babc9))

### Features

- **fhempy**: Receive all fhem events in fhempy
  ([`0aad85a`](https://github.com/fhempy/fhempy/commit/0aad85a1dccb1efb514fb2925175f7ee60199e67))


## v0.1.410 (2022-08-12)

### Bug Fixes

- **xiaomi_tokens**: Fix newline from readings
  ([`4bba6f3`](https://github.com/fhempy/fhempy/commit/4bba6f3398d5b6e95e29c6be637c4b73aaa67ae9))

### Chores

- Update controls
  ([`a20c818`](https://github.com/fhempy/fhempy/commit/a20c8183ca29a44c7617ca80a7fa0fddf91d1228))


## v0.1.409 (2022-08-12)

### Bug Fixes

- **xiaomi_tokens**: Fix rstrip
  ([`9e5bc0d`](https://github.com/fhempy/fhempy/commit/9e5bc0dfc486b9815c5b1dd8c614c1d04f2d40a8))

### Chores

- Update controls
  ([`6d1c1ad`](https://github.com/fhempy/fhempy/commit/6d1c1ad9712ac2433e8d6c61dc424e17ab8dc136))


## v0.1.408 (2022-08-12)

### Bug Fixes

- **fhempy**: Migrate to fhempy
  ([`33ad82a`](https://github.com/fhempy/fhempy/commit/33ad82ae0c0f3f212af442d6075c2b05beb8ce8a))

- **fhempy**: Migrate to fhempyServer
  ([`710f79e`](https://github.com/fhempy/fhempy/commit/710f79e281b522eec6a1de3ffeaefc04f2bca429))

- **xiaomi_tokens**: Remove newline from username, password
  ([`1e5ef64`](https://github.com/fhempy/fhempy/commit/1e5ef642e94df0d10e29fc118bbbc862b6332d97))

### Chores

- Update controls
  ([`d9a85c3`](https://github.com/fhempy/fhempy/commit/d9a85c3e09023b786527b244b9081591d2595f6c))


## v0.1.407 (2022-08-12)

### Bug Fixes

- **fhempy**: Log utf-8 decode error
  ([`5249cee`](https://github.com/fhempy/fhempy/commit/5249ceeb5b4fb966018be6815863cf918e4eedcd))

### Chores

- Update controls
  ([`0da79ba`](https://github.com/fhempy/fhempy/commit/0da79ba09ff219c55dbefdc57cf8124b52279b7a))


## v0.1.406 (2022-08-12)

### Bug Fixes

- **fhempy**: Fix sendBackError without id
  ([`c32c271`](https://github.com/fhempy/fhempy/commit/c32c271fdc63b4d9303a250af8c32f150f80e118))

### Chores

- Update controls
  ([`30bd1db`](https://github.com/fhempy/fhempy/commit/30bd1db13fe9ffab0be6e12c956691aa753ecfb0))


## v0.1.405 (2022-08-11)

### Bug Fixes

- **fhempy**: Send back error on json error
  ([`7d951d1`](https://github.com/fhempy/fhempy/commit/7d951d1dc87f4d8a879ffd0d785dc1440367e81e))

- **fhempy**: Send binary data via websocket
  ([`912f15f`](https://github.com/fhempy/fhempy/commit/912f15f06d08c9ced432ae2a6760d65c0d27ea80))

### Chores

- Update controls
  ([`a83d482`](https://github.com/fhempy/fhempy/commit/a83d48249a32231f1794eb9fc6261a154a893f49))


## v0.1.404 (2022-08-11)

### Bug Fixes

- **fhempy**: Fix message handling
  ([`6c3a835`](https://github.com/fhempy/fhempy/commit/6c3a8351ac1c6269d0208f4ea27a9d81c687a363))

### Chores

- Update controls
  ([`9b2de63`](https://github.com/fhempy/fhempy/commit/9b2de63a159c493e8bcbe8d27685b9889d2b0818))


## v0.1.403 (2022-08-11)

### Bug Fixes

- **esphome**: Update esphome lib
  ([`6cff272`](https://github.com/fhempy/fhempy/commit/6cff2724203a6ae50feaf909c59dce2dac7da3ad))

- **fhem_forum**: Fix state reading
  ([`6f42906`](https://github.com/fhempy/fhempy/commit/6f42906e7436303df50dd086d1cfb9e968b502aa))

### Chores

- Update controls
  ([`b9ecef7`](https://github.com/fhempy/fhempy/commit/b9ecef78f9818f10882f792614c3399cf6844788))

### Features

- **fhempy**: Support binary messages from fhem
  ([`63d8b92`](https://github.com/fhempy/fhempy/commit/63d8b92ecb6a0aa6eb08720eb6e20b9b43438176))


## v0.1.402 (2022-08-10)

### Bug Fixes

- **fhempy**: Fix disconnected icon
  ([`05994b9`](https://github.com/fhempy/fhempy/commit/05994b970a69b032abf2b8a35e213f2fcc11eb8f))

### Chores

- Update controls
  ([`4dd2092`](https://github.com/fhempy/fhempy/commit/4dd209287af731871f0c5a6da3a2c6a95df3872d))


## v0.1.401 (2022-08-10)

### Bug Fixes

- **fhempy**: Update available fhempy version every 12 hours
  ([`8af8092`](https://github.com/fhempy/fhempy/commit/8af8092ff0a76b39e3827b97a54223324967f441))

### Chores

- Update controls
  ([`27f5849`](https://github.com/fhempy/fhempy/commit/27f584967a76883da6114af3834fbe24c4a4fcfc))


## v0.1.400 (2022-08-10)

### Bug Fixes

- **fhempy**: Always show update icon in BindingsIo device
  ([`cb322da`](https://github.com/fhempy/fhempy/commit/cb322da3014d80f3f17686d81594eee54eaa4621))

### Chores

- Update controls
  ([`ff3e06e`](https://github.com/fhempy/fhempy/commit/ff3e06e30c52b2421b1428fbf700ae2e4088c91d))


## v0.1.399 (2022-08-10)

### Chores

- Update controls
  ([`6fe451c`](https://github.com/fhempy/fhempy/commit/6fe451c64be17fbfff673536d2f7b02063387a6c))

### Features

- **fhempy**: Add info about available update
  ([`23fd613`](https://github.com/fhempy/fhempy/commit/23fd613b9f6430b85c8371e1edbcdb4dd3f2f0f3))


## v0.1.398 (2022-08-10)

### Bug Fixes

- **fhem_forum**: Fix state reading
  ([`e0abe40`](https://github.com/fhempy/fhempy/commit/e0abe40e32ffe4b842e6f83252f00846c9159e8c))

- **fhempy**: Fix README for blocking code
  ([`81e332f`](https://github.com/fhempy/fhempy/commit/81e332fcad42a8c00f8ab2a270d4c65bca3b7a5b))

### Chores

- Update controls
  ([`a1f3b32`](https://github.com/fhempy/fhempy/commit/a1f3b32af2f04516732d4dd2d05e8abd194679e3))


## v0.1.397 (2022-08-10)

### Chores

- Update controls
  ([`a5910f2`](https://github.com/fhempy/fhempy/commit/a5910f26e63a816ef0f28f592db33ce3c8552dd3))

### Features

- **miio**: Update python-miio lib
  ([`b5b65ac`](https://github.com/fhempy/fhempy/commit/b5b65acab2ceabeb25b25eeab190021ccbfc7e0a))


## v0.1.396 (2022-08-10)

### Bug Fixes

- **fhem_forum**: Fix keyword handling and state reading
  ([`a6af955`](https://github.com/fhempy/fhempy/commit/a6af955e48fbed5457f18ceed794526856be6e23))

- **fhem_forum**: Fix state
  ([`7371bf4`](https://github.com/fhempy/fhempy/commit/7371bf40b6860ac585d606aa1812c1babc99668d))

- **fhempy**: Change timeout to 60s on shutdown/restart
  ([`0b87dbf`](https://github.com/fhempy/fhempy/commit/0b87dbfef46fcdc5b44ab7f9f6e44ccdbb297ba0))

### Chores

- Update controls
  ([`b608988`](https://github.com/fhempy/fhempy/commit/b60898869f7db0f09e16ddbfd9810f70973977f3))

### Features

- **geizhals**: Add alias attr, best store reading and store availability
  ([`874d5c9`](https://github.com/fhempy/fhempy/commit/874d5c9b6c437b2128d0131c0135e9457b3bd363))


## v0.1.395 (2022-08-10)

### Chores

- Update controls
  ([`6cdffbe`](https://github.com/fhempy/fhempy/commit/6cdffbe5b2d2fe3e76f7b787d01a0b53dca79d90))

### Features

- **fhem_forum**: Check FHEM forum for updates
  ([`4e843e0`](https://github.com/fhempy/fhempy/commit/4e843e024fb8cd7ad6f14a48f4c58b0929b9b33a))


## v0.1.394 (2022-08-09)

### Bug Fixes

- **fhempy**: Fix restart/shutdown issues
  ([`8198930`](https://github.com/fhempy/fhempy/commit/8198930a92ca50c86db8c91e8e12a3466dd98447))

- **geizhals**: Change default update interval
  ([`e11770e`](https://github.com/fhempy/fhempy/commit/e11770e95aa05cb509db6604572ae8f9941360a6))

- **google_weather**: Add headers
  ([`5b0d423`](https://github.com/fhempy/fhempy/commit/5b0d4237cd37df7bbf71d963f5cd834273969d66))

### Chores

- Update controls
  ([`f3d8c1b`](https://github.com/fhempy/fhempy/commit/f3d8c1bc39b11f8e1a3c9af5c969e8ee62164597))


## v0.1.393 (2022-08-08)

### Chores

- Update controls
  ([`2115f4b`](https://github.com/fhempy/fhempy/commit/2115f4b54675486416f7ef2186eae967060b9fdf))

### Features

- **geizhals**: Add link reading
  ([`fd9ee3a`](https://github.com/fhempy/fhempy/commit/fd9ee3a876fe624d2a6f8e14690b670521dd546c))


## v0.1.392 (2022-08-07)

### Bug Fixes

- **tuya**: Correct current, power values
  ([`229d549`](https://github.com/fhempy/fhempy/commit/229d54968dd365662ccde90bc81207715a638991))

- **warema**: Add README
  ([`f836930`](https://github.com/fhempy/fhempy/commit/f8369301590ee560fa25beeeeecdc3ad79aac107))

### Chores

- Update controls
  ([`369b14d`](https://github.com/fhempy/fhempy/commit/369b14d12743100f9d1fde1bdcfe0bbfca6db53b))


## v0.1.391 (2022-08-07)

### Bug Fixes

- **tuya**: Fix dp readings when locally not detected
  ([`e4b5f92`](https://github.com/fhempy/fhempy/commit/e4b5f928d6dc9e8f61bd6ebd35200016f51aa0fc))

### Chores

- Update controls
  ([`d5df523`](https://github.com/fhempy/fhempy/commit/d5df5235f4ce13682fdba6833bed0a88b135e172))


## v0.1.390 (2022-08-06)

### Bug Fixes

- **tuya**: Add debug msgs
  ([`53732a9`](https://github.com/fhempy/fhempy/commit/53732a97581df0b4e55037d751ebc92677b5d236))

### Chores

- Update controls
  ([`3066b47`](https://github.com/fhempy/fhempy/commit/3066b47172dd7ca578b2c8c6604471d708f533d7))


## v0.1.389 (2022-08-06)

### Chores

- Update controls
  ([`c10d115`](https://github.com/fhempy/fhempy/commit/c10d1156583cada247fcdb974a8d94a815710530))

### Features

- **kia_hyundai**: Support commands
  ([`4fa92bf`](https://github.com/fhempy/fhempy/commit/4fa92bfc36fc030b24a8ec8d19ea9deae1611119))


## v0.1.388 (2022-08-06)

### Chores

- Update controls
  ([`52d10a5`](https://github.com/fhempy/fhempy/commit/52d10a5e9f29b102075776adab8dd361c8d63be7))

### Features

- **kia_hyundai**: Initial release for Kia / Hyundai cars
  ([`08987cb`](https://github.com/fhempy/fhempy/commit/08987cbeedcf8ed235e952950a6f0d5cf13606eb))


## v0.1.387 (2022-08-06)

### Chores

- Update controls
  ([`95f07b7`](https://github.com/fhempy/fhempy/commit/95f07b7e2446cb25025d84c59e28b5b74f1acb26))

### Features

- **tuya**: Support Json for category zndb devices
  ([`53209ff`](https://github.com/fhempy/fhempy/commit/53209ff361fabfe3d8b6dc4014753234cbbe0487))


## v0.1.386 (2022-08-05)

### Bug Fixes

- **fhempy**: Support string format for flatten_json
  ([`d7457a8`](https://github.com/fhempy/fhempy/commit/d7457a851d0374fc1fda76ece0fa775f7c3234f0))

- **fusionsolar**: Better error handling
  ([`03d67f3`](https://github.com/fhempy/fhempy/commit/03d67f3e0b191be42d8c08f7b2e3d949624bbb85))

### Chores

- Update controls
  ([`91e6682`](https://github.com/fhempy/fhempy/commit/91e66822952117e99431bf6ddd2a6edd56d46a72))

### Features

- **tuya**: Split json into multiple readings
  ([`366d729`](https://github.com/fhempy/fhempy/commit/366d729267d27c9603bef1bbe1a929ef5cca9f97))


## v0.1.385 (2022-08-04)

### Chores

- Update controls
  ([`7a80ba6`](https://github.com/fhempy/fhempy/commit/7a80ba640fe3a991846248801df29dc026eb7319))

### Features

- **geizhals**: Add geizhals module
  ([`dda5f09`](https://github.com/fhempy/fhempy/commit/dda5f0989f2adb395c1ac9b3be9157f2a4421512))


## v0.1.384 (2022-08-04)

### Bug Fixes

- **google_weather**: Fix replace command
  ([`311ee9c`](https://github.com/fhempy/fhempy/commit/311ee9c9adc10d481b89819be532d1b212c905ec))

### Chores

- Update controls
  ([`3f225b7`](https://github.com/fhempy/fhempy/commit/3f225b7c7592480fe99bdbd46b7c5850b1e3cffd))

### Features

- **geizhals**: Retrieve best prices from geizhals
  ([`b6c935e`](https://github.com/fhempy/fhempy/commit/b6c935e75521d9432b18541aa9c2d55f86c19b6d))


## v0.1.383 (2022-08-04)

### Chores

- Update controls
  ([`07e723b`](https://github.com/fhempy/fhempy/commit/07e723b219b8342d6bc38b38c816b122726e69e6))

### Features

- **google_weather**: Add hourly weather data
  ([`65101c3`](https://github.com/fhempy/fhempy/commit/65101c33101c5a8996d3ab07cbccd1728fff8580))


## v0.1.382 (2022-08-03)

### Chores

- Update controls
  ([`60f37c9`](https://github.com/fhempy/fhempy/commit/60f37c98bf390c0ab39a975ab029bcc429f4195a))


## v0.1.381 (2022-08-03)

### Bug Fixes

- **gree_climate**: Update greeclimate lib
  ([`db874ed`](https://github.com/fhempy/fhempy/commit/db874ed9a002ecf6ba4906501a08fbf09ad4370c))

- **zigbee2mqtt**: Fix restart
  ([`d872abd`](https://github.com/fhempy/fhempy/commit/d872abd0581c045a4beac6c5f11a4bcc1fcbf1bc))

### Chores

- Update controls
  ([`f3d65ce`](https://github.com/fhempy/fhempy/commit/f3d65ce808aa12097c97a86391e230bfab4fe847))

- Update naming
  ([`e1aa1cc`](https://github.com/fhempy/fhempy/commit/e1aa1ccfcb32e72ea8195bc5212ef355dc73fb9b))

### Features

- **google_weather**: Add google weather
  ([`6a45ff5`](https://github.com/fhempy/fhempy/commit/6a45ff5f23a2fc545075ee22186507d44e0cf3a6))


## v0.1.380 (2022-07-16)

### Bug Fixes

- **fhempy**: Handle defmod/modify properly
  ([`c0e29df`](https://github.com/fhempy/fhempy/commit/c0e29df6ac8cb38c8c12bfe1185414bb3d85daf4))

### Chores

- Update controls
  ([`e09a9f2`](https://github.com/fhempy/fhempy/commit/e09a9f29abd3fe349f6c4157240dd3afea5462a7))


## v0.1.379 (2022-07-15)

### Bug Fixes

- **gree_climate**: Retry to establish connection on startup
  ([`4a8141c`](https://github.com/fhempy/fhempy/commit/4a8141c47d4a6829ac50e700df59d3ab358d3df3))

### Chores

- Update controls
  ([`43ec5aa`](https://github.com/fhempy/fhempy/commit/43ec5aaceef7a1b86bab6c66d963f02bf52002fb))


## v0.1.378 (2022-07-13)

### Bug Fixes

- **fusionsolar**: Fix login procedure
  ([`a2387c1`](https://github.com/fhempy/fhempy/commit/a2387c12f9ba53a5ac1b6d79b5785f41441aaf98))

### Chores

- Update controls
  ([`f639680`](https://github.com/fhempy/fhempy/commit/f63968072338b62ad397389b971dbc713879b6aa))


## v0.1.377 (2022-07-13)

### Bug Fixes

- **fusionsolar**: Add debug output
  ([`ba2c97f`](https://github.com/fhempy/fhempy/commit/ba2c97f52e0fded216cfb2231175a54bce1fe7c5))

### Chores

- Update controls
  ([`36ee2ee`](https://github.com/fhempy/fhempy/commit/36ee2ee64c96b35d752f65817af7ba49ce9361a9))


## v0.1.376 (2022-07-12)

### Bug Fixes

- **fhempy**: Fix ssdp
  ([`95febe2`](https://github.com/fhempy/fhempy/commit/95febe2d1b9f79d0ab8d267d77d8e683d7adec19))

### Chores

- Update controls
  ([`3d0e182`](https://github.com/fhempy/fhempy/commit/3d0e18280f1c5632a682c282e92766d03df387ee))


## v0.1.375 (2022-07-12)

### Bug Fixes

- **fhempy**: Update cryptography, aiohttp, async-upnp-client
  ([`7d7f654`](https://github.com/fhempy/fhempy/commit/7d7f65438335d5efaee9a2cc1cd113486562bd5d))

### Chores

- Update controls
  ([`62bcdb2`](https://github.com/fhempy/fhempy/commit/62bcdb257969e45990b941ea0950d7a17b42e63d))


## v0.1.374 (2022-07-12)

### Bug Fixes

- **dlna_dmr**: Fix manifest
  ([`98a7f03`](https://github.com/fhempy/fhempy/commit/98a7f036650546c7fc55303e568398569918d960))

### Chores

- Update controls
  ([`8beda46`](https://github.com/fhempy/fhempy/commit/8beda4660122d67fd4089443ec9f7bd84d12127c))


## v0.1.373 (2022-07-12)

### Bug Fixes

- **wienerlinien**: Fix requirements
  ([`85679d4`](https://github.com/fhempy/fhempy/commit/85679d48a1c970f0824b7f0aaeaced057fc7a136))

### Chores

- Update controls
  ([`258571b`](https://github.com/fhempy/fhempy/commit/258571b7c33977107954db1a50ef10e8d3f60287))


## v0.1.372 (2022-07-12)

### Bug Fixes

- **fhempy**: Fix aiohttp bug
  ([`2cd64fd`](https://github.com/fhempy/fhempy/commit/2cd64fd25819b47a749d6accd6741d1e22584625))

### Chores

- Update controls
  ([`29107a4`](https://github.com/fhempy/fhempy/commit/29107a442be79f2474e3b821c6f328b0cf310b10))


## v0.1.371 (2022-07-12)

### Bug Fixes

- **fhempy**: Disable events because of utf-8 bug
  ([`3a3bf25`](https://github.com/fhempy/fhempy/commit/3a3bf25f2535ff2fadc490c7a917c40b9e11b94e))

### Chores

- Update controls
  ([`9c95ef9`](https://github.com/fhempy/fhempy/commit/9c95ef9bc03c8fdc4e2d6b2c28966c9c54f2fee6))


## v0.1.370 (2022-07-10)

### Chores

- Update controls
  ([`923f781`](https://github.com/fhempy/fhempy/commit/923f781995a8a9048787c0fa694c20d442c4fcff))

### Features

- **fusionsolar**: Breaking CHANGE, see README. Username/password support instead of sessionid.
  ([`0a3d94d`](https://github.com/fhempy/fhempy/commit/0a3d94de9fa15d854e28076684fbf033039f0c0c))


## v0.1.369 (2022-07-09)

### Bug Fixes

- **fhempy**: Fix event handling
  ([`8649e04`](https://github.com/fhempy/fhempy/commit/8649e04cda8fde246a0ee4c187af1f74a4b3c79a))

- **fusionsolar**: Support new web api
  ([`31423a8`](https://github.com/fhempy/fhempy/commit/31423a8f1309eb4c46607c70e4608dbca13dab82))

- **googlecast**: Update pychromecast lib
  ([`d30c288`](https://github.com/fhempy/fhempy/commit/d30c288f020978b525ea2ef8d27f3d02b6afaa0c))

- **tuya**: Prevent error when attr dp_xx is not available localy
  ([`30ebebf`](https://github.com/fhempy/fhempy/commit/30ebebff1af3aaede5a8ff01ad96642229c970a0))

### Chores

- Update controls
  ([`e83bab5`](https://github.com/fhempy/fhempy/commit/e83bab50743074a05f2c57d19e2c376f594f7c83))

### Features

- **volvo_software_update**: New module which notifies about volvo software updates
  ([`aada589`](https://github.com/fhempy/fhempy/commit/aada58901979f5c79d2ddbc8640890cd21e6e957))


## v0.1.368 (2022-06-20)

### Bug Fixes

- **fhempy**: Fix ble disconnect failure
  ([`1142d94`](https://github.com/fhempy/fhempy/commit/1142d94de4a365449b531acdc71995045149fe35))

- **fhempy**: Fix naming
  ([`6b7ddc2`](https://github.com/fhempy/fhempy/commit/6b7ddc2dc71483d0b08bc3d9a38c354746ce4818))

- **fusionsolar**: Fix string energy
  ([`f015ac7`](https://github.com/fhempy/fhempy/commit/f015ac71d4b7c0908ecbaa74bc6f7ab29f020788))

### Chores

- Update controls
  ([`3c714dc`](https://github.com/fhempy/fhempy/commit/3c714dcb3325b9614c2d6804365c4b763aa1999b))


## v0.1.367 (2022-06-17)

### Bug Fixes

- **fusionsolar**: Fix string_output_power
  ([`4f83d8a`](https://github.com/fhempy/fhempy/commit/4f83d8ab6b3a04820ce7dc75b10a11d23f0a743c))

### Chores

- Update controls
  ([`5eaba85`](https://github.com/fhempy/fhempy/commit/5eaba855e445f587bb13b13289ff0a30f4ba1857))


## v0.1.366 (2022-06-16)

### Bug Fixes

- **fusionsolar**: Fix NoneType exception
  ([`9cc40c3`](https://github.com/fhempy/fhempy/commit/9cc40c3bc188b8a4deb1ed7c2193828b7f0a7264))

### Chores

- Update controls
  ([`e4ff7aa`](https://github.com/fhempy/fhempy/commit/e4ff7aa4b8eabb66bc1f54a7834e9e5bacbaebda))


## v0.1.365 (2022-06-15)

### Bug Fixes

- **tuya**: Do not raise exception if decoding fails
  ([`1371ca4`](https://github.com/fhempy/fhempy/commit/1371ca4376c5365b940d94074363796286cf418e))

### Chores

- Update controls
  ([`44bf295`](https://github.com/fhempy/fhempy/commit/44bf295a8a2ff10070c4f905eaed59c41037a581))


## v0.1.364 (2022-06-14)

### Bug Fixes

- **tuya**: Add logging if payload decoding fails
  ([`79953c5`](https://github.com/fhempy/fhempy/commit/79953c5de67e1f1e950336cbec6d32903af8da67))

### Chores

- Update controls
  ([`248d9d2`](https://github.com/fhempy/fhempy/commit/248d9d2e99473386c5bb6d9d2e0a9c860f73231e))


## v0.1.363 (2022-06-13)

### Bug Fixes

- **fusionsolar**: Prevent token to expire
  ([`9629bfb`](https://github.com/fhempy/fhempy/commit/9629bfb16133595248c6b5d3df856483c546e67b))

- **gfprobt**: Do not send parallel commands
  ([`3f1e504`](https://github.com/fhempy/fhempy/commit/3f1e504cf6992337abb0886d4f19316dd42c2915))

- **gfprobt**: Fix adjust
  ([`54427b2`](https://github.com/fhempy/fhempy/commit/54427b2e3f9aade0ba6400b58cbeea48574d1c95))

### Chores

- Update controls
  ([`fa43ebe`](https://github.com/fhempy/fhempy/commit/fa43ebe9ec7eb646800f11e993cadb61d59025c1))


## v0.1.362 (2022-06-10)

### Chores

- Update controls
  ([`3a1e82e`](https://github.com/fhempy/fhempy/commit/3a1e82ee5bb24ac5c2c8e1bc77d266072f0c0fb4))

### Features

- **fusionsolar**: Add string_output_power
  ([`84bdaa1`](https://github.com/fhempy/fhempy/commit/84bdaa155871bd199c21a46e87af5e690c803484))


## v0.1.361 (2022-06-10)

### Bug Fixes

- **fhempy**: Fix local restart
  ([`3842026`](https://github.com/fhempy/fhempy/commit/38420261e3176d6cc43b32f73c219833706efe50))

- **fusionsolar**: Add idle call
  ([`987a88a`](https://github.com/fhempy/fhempy/commit/987a88ab4f91e68f96e745db2acebb0a59f3bc28))

### Chores

- Update controls
  ([`d9319de`](https://github.com/fhempy/fhempy/commit/d9319deface61203b28ed17fca0734b88f313f51))


## v0.1.360 (2022-06-04)

### Bug Fixes

- **googlecast**: Update lib and fix protobuf
  ([`bf73a18`](https://github.com/fhempy/fhempy/commit/bf73a182363dc39bcafc9570ec0b3579f484c814))

### Chores

- Update controls
  ([`a978428`](https://github.com/fhempy/fhempy/commit/a97842866edda2d01650636f0561b1c0d35aa56a))


## v0.1.359 (2022-06-04)

### Bug Fixes

- **fusionsolar**: Fix division by zero exception
  ([`765982c`](https://github.com/fhempy/fhempy/commit/765982c9401c08aa1d400b23128888a3c4acaa19))

- **tuya**: Improve state text when device couldn't be discovered
  ([`2db8add`](https://github.com/fhempy/fhempy/commit/2db8addc3bcd993f6294b8211c72a2b065a0eab4))

### Chores

- Update controls
  ([`9b1ab09`](https://github.com/fhempy/fhempy/commit/9b1ab09ea3a698548585bf53e48336d971eace5d))


## v0.1.358 (2022-05-23)

### Bug Fixes

- **fhempy**: Downgrade libraries to working versions
  ([`8ba4662`](https://github.com/fhempy/fhempy/commit/8ba46629905c6233ef3a79ae204e0d7dc468fd8d))

### Chores

- Update controls
  ([`490f989`](https://github.com/fhempy/fhempy/commit/490f98974095cbc8cc0ac5dcfaf5e7f74f44411f))


## v0.1.357 (2022-05-19)

### Bug Fixes

- **fhempy**: Revert aiohttp version
  ([`905dfe0`](https://github.com/fhempy/fhempy/commit/905dfe01af0aeb3a7894aa945b855370e2486ec5))

### Chores

- Update controls
  ([`844fa03`](https://github.com/fhempy/fhempy/commit/844fa0321f51d4af9045c8d598bfe1d4b98a56b2))


## v0.1.356 (2022-05-19)

### Bug Fixes

- **fhempy**: Cleanup imports
  ([`d66b01a`](https://github.com/fhempy/fhempy/commit/d66b01a6e0ff1d70feb6b34b12910066dd558a0b))

- **fhempy**: Update libraries
  ([`20f40b8`](https://github.com/fhempy/fhempy/commit/20f40b86fbccc160f254cf2d184e301eccb8e8fe))

### Chores

- Update controls
  ([`ac89578`](https://github.com/fhempy/fhempy/commit/ac8957856330d068b8cae382a15261c2591c4bbc))


## v0.1.355 (2022-05-19)

### Bug Fixes

- **fhempy**: Update zeroconf to 0.38.6
  ([`4f60df8`](https://github.com/fhempy/fhempy/commit/4f60df8a79f804b97016588aefb80d3575e7bb5f))

### Chores

- Update controls
  ([`cdae011`](https://github.com/fhempy/fhempy/commit/cdae01102ea1eab807bac964132dda1b6df2283c))


## v0.1.354 (2022-05-19)

### Bug Fixes

- **fhempy**: Deactivate events
  ([`40bd9a4`](https://github.com/fhempy/fhempy/commit/40bd9a44c42ea9081f9db00c8b0e785dd4fcb21d))

### Chores

- Update controls
  ([`bd67ce2`](https://github.com/fhempy/fhempy/commit/bd67ce2a99d45a469b370441325328fa9ed90dfc))


## v0.1.353 (2022-05-19)

### Bug Fixes

- **fhempy**: Revert event handling
  ([`f020c34`](https://github.com/fhempy/fhempy/commit/f020c34d1c790ce831bf50db86f1ddd950735d82))

### Chores

- Update controls
  ([`296a0fe`](https://github.com/fhempy/fhempy/commit/296a0fe5c2d790aa520ffe648d2d3e992b9c136c))


## v0.1.352 (2022-05-19)

### Bug Fixes

- **fhempy**: Fix event handling (?)
  ([`ba5e9c4`](https://github.com/fhempy/fhempy/commit/ba5e9c42f3a28ded54d31ec6d2fb2e8a8291ecfe))

### Chores

- Update controls
  ([`44d36a6`](https://github.com/fhempy/fhempy/commit/44d36a67efa8fb8ef7d8eb84bdf9dfe3f933a1c8))


## v0.1.351 (2022-05-18)

### Chores

- Update controls
  ([`dc66fdd`](https://github.com/fhempy/fhempy/commit/dc66fdde6ce9740c69b0b5974af0389c09b55056))

### Features

- **fusionsolar**: Support battery values
  ([`f0a67cd`](https://github.com/fhempy/fhempy/commit/f0a67cd9362c324cf73cf413f2fa4a9a3b15fe5f))


## v0.1.350 (2022-05-18)

### Bug Fixes

- **fusionsolar**: Fix if battery in use
  ([`ad7c12f`](https://github.com/fhempy/fhempy/commit/ad7c12f6970b92a49bab10999498ef11daed3847))

### Chores

- Update controls
  ([`d0b02a8`](https://github.com/fhempy/fhempy/commit/d0b02a8ccaa65e2c17c3bebb5ebd6013059d6577))


## v0.1.349 (2022-05-18)

### Bug Fixes

- **fusionsolar**: Fix region usage in define
  ([`d388160`](https://github.com/fhempy/fhempy/commit/d38816072464b140ef774f0d003820935c640b8a))

### Chores

- Update controls
  ([`f38eef8`](https://github.com/fhempy/fhempy/commit/f38eef8822119638f391c654668f85c3f5ca1614))


## v0.1.348 (2022-05-16)

### Bug Fixes

- **fhempy**: Deactivate events as long as encoding issues are not fixed
  ([`55353e9`](https://github.com/fhempy/fhempy/commit/55353e922902a655d4efda95b9897e467bf56689))

- **fhempy**: Rename PyBinding class to fhempy
  ([`259507d`](https://github.com/fhempy/fhempy/commit/259507d668c101778f58a03bd22ba95632e05652))

### Chores

- Update controls
  ([`1dceb73`](https://github.com/fhempy/fhempy/commit/1dceb736129efa97c46569953cc58dbd59b18271))


## v0.1.347 (2022-05-16)

### Bug Fixes

- **fhempy**: Fix for non string events
  ([`fdccd1f`](https://github.com/fhempy/fhempy/commit/fdccd1f41a17ae0e41904bcff7dc7a7ec7466923))

### Chores

- Update controls
  ([`f5d5d42`](https://github.com/fhempy/fhempy/commit/f5d5d4219ad7f9545b36666e624ac37615e99905))


## v0.1.346 (2022-05-15)

### Bug Fixes

- **miio**: Set offline when no reply on status call
  ([`57c4908`](https://github.com/fhempy/fhempy/commit/57c49089e49119770b1ef673fcbbe30f2a98fef1))

### Chores

- Update controls
  ([`9180558`](https://github.com/fhempy/fhempy/commit/9180558b21491a7277baa294842eccb2e78d5f17))


## v0.1.345 (2022-05-15)

### Bug Fixes

- **fhempy**: Add SIGINT handling
  ([`c2ab429`](https://github.com/fhempy/fhempy/commit/c2ab42979241cce82cd250a72046023855330427))

### Chores

- Update controls
  ([`61ee2c4`](https://github.com/fhempy/fhempy/commit/61ee2c408863615cb7536754828fd9527455f9a6))

### Features

- **fhempy**: Support FHEM events (register_event_listener)
  ([`1c4e38b`](https://github.com/fhempy/fhempy/commit/1c4e38bc830b5a6bd9b3c2e05bd55ae7d041ff93))


## v0.1.344 (2022-05-14)

### Bug Fixes

- **esphome**: Fix long running set functions
  ([`48fbf28`](https://github.com/fhempy/fhempy/commit/48fbf28f7b0b7bc38137d4ad13ea6604064d9587))

- **gfprobt**: Fix loop on asyncio cancel
  ([`7fc9075`](https://github.com/fhempy/fhempy/commit/7fc9075e9cea31cd4609ad7b77446579e8c1b0dd))

### Chores

- Update controls
  ([`e112258`](https://github.com/fhempy/fhempy/commit/e112258216984638051ff02d4c511ff5557f0f8e))


## v0.1.343 (2022-05-14)

### Bug Fixes

- **zigbee2mqtt**: Fix function arguments
  ([`790b00a`](https://github.com/fhempy/fhempy/commit/790b00a646581eab4c1739814c2e6ee78fadca6b))

### Chores

- Update controls
  ([`3e942bc`](https://github.com/fhempy/fhempy/commit/3e942bc3d983356e0ef9348881b0db90736a43d0))


## v0.1.342 (2022-05-14)

### Bug Fixes

- **fhempy**: Use os._exit again
  ([`9c64c08`](https://github.com/fhempy/fhempy/commit/9c64c081f52edfe957cbcabec115021313a98c22))

- **zigbee2mqtt**: Some restart fixes, z2m takes about 15s to shutdown correctly
  ([`20d6761`](https://github.com/fhempy/fhempy/commit/20d676147c21a241f1beb9e28a853978d607b28b))

### Chores

- Update controls
  ([`b610481`](https://github.com/fhempy/fhempy/commit/b610481c3af82873100c817e00caf6733291e744))


## v0.1.341 (2022-05-14)

### Bug Fixes

- **esphome**: Fix possible zombie process
  ([`8140d62`](https://github.com/fhempy/fhempy/commit/8140d62cbb122e53f69770e9deffa64a1ec4cbd4))

- **zigbee2mqtt**: Fix possible zombie process
  ([`bc8102b`](https://github.com/fhempy/fhempy/commit/bc8102b2768685494080a1329c83c54baca0b1ce))

### Chores

- Update controls
  ([`647c4e5`](https://github.com/fhempy/fhempy/commit/647c4e58afe7fd2a1d7cd22bfd3d94f3b7169799))


## v0.1.340 (2022-05-14)

### Bug Fixes

- **fhempy**: Use os._exit if undefine fails to ensure exit
  ([`c634917`](https://github.com/fhempy/fhempy/commit/c63491715c28d1ba0020e20bf961fc34b507e226))

- **zigbee2mqtt**: Wait longer for z2m to stop
  ([`7bab4d9`](https://github.com/fhempy/fhempy/commit/7bab4d97c208e18d637bb22b90c19e7ef1e2ea0f))

### Chores

- Update controls
  ([`497cb2c`](https://github.com/fhempy/fhempy/commit/497cb2cbc0a0d7905bf58db653345966fb5ae0f1))


## v0.1.339 (2022-05-14)

### Bug Fixes

- **gfprobt**: Disconnect on Undefine
  ([`8ab7a81`](https://github.com/fhempy/fhempy/commit/8ab7a81f3ff80ed55a0d699171e92666b4abeac9))

### Chores

- Update controls
  ([`b6c9776`](https://github.com/fhempy/fhempy/commit/b6c97762c47d1249e042d8083e3ad446676cd8f6))


## v0.1.338 (2022-05-13)

### Bug Fixes

- **eq3bt**: Fix Undefine when not yet connected
  ([`ebdbe92`](https://github.com/fhempy/fhempy/commit/ebdbe92dcbbb1f3d5e57a6c311e8ef6a25b31900))

- **fhempy**: Fix Undefine calls when stopped
  ([`2f62033`](https://github.com/fhempy/fhempy/commit/2f620330e70c28d77137db840fd0570b0c56adf5))

### Chores

- Update controls
  ([`014f312`](https://github.com/fhempy/fhempy/commit/014f312c4c119403a91edaaef78558403565f95f))


## v0.1.337 (2022-05-13)

### Bug Fixes

- **eq3bt**: Disconnect on Undefine
  ([`bbd52d0`](https://github.com/fhempy/fhempy/commit/bbd52d0a3b91f0e0fe2088231e9a361fd152db86))

### Chores

- Update controls
  ([`29600bb`](https://github.com/fhempy/fhempy/commit/29600bbff1a1748468689679364a5cbb178162f9))


## v0.1.336 (2022-05-13)

### Bug Fixes

- **esphome**: Better stop process handling
  ([`8efa358`](https://github.com/fhempy/fhempy/commit/8efa3588f8565d1070054f439c4cfc17f0f14dfd))

- **zigbee2mqtt**: Better stop process handling
  ([`46ac614`](https://github.com/fhempy/fhempy/commit/46ac6143c1c85cde01365eaa62ee1d34d5088ef3))

- **zigbee2mqtt**: Code style improvement
  ([`39f6bca`](https://github.com/fhempy/fhempy/commit/39f6bcace4074195741973593e369c05737befbd))

### Chores

- Update controls
  ([`52a73b9`](https://github.com/fhempy/fhempy/commit/52a73b9ca53208eb203a230c51c0b3e218cdaa16))


## v0.1.335 (2022-05-10)

### Bug Fixes

- **spotify**: Update spotipy to 2.19.0
  ([`77d8ee2`](https://github.com/fhempy/fhempy/commit/77d8ee2589e14b32132a7458bad745c78118a829))

### Chores

- Update controls
  ([`5367e21`](https://github.com/fhempy/fhempy/commit/5367e21a980ab055506bf6654542d8b205d17c19))

### Features

- **fhempy**: Support peer restart from FHEM
  ([`ce7803a`](https://github.com/fhempy/fhempy/commit/ce7803a9672f460e6599cec899b0d1787f69dfea))


## v0.1.334 (2022-05-10)

### Bug Fixes

- **fhempy**: Add update info log
  ([`920d4c9`](https://github.com/fhempy/fhempy/commit/920d4c9fddd911a0fa0dc872d7bcd5b9ea61bb07))

- **fhempy**: Close websockets on restart
  ([`729a65e`](https://github.com/fhempy/fhempy/commit/729a65e83f8d322ecaf05b2dbef1818fdfc96935))

- **fhempy**: Fix stash for release script
  ([`ef9fada`](https://github.com/fhempy/fhempy/commit/ef9fadad91908550ac7bac17d381266b67fa887e))

- **fhempy**: Update websockets to 10.3
  ([`b0313d0`](https://github.com/fhempy/fhempy/commit/b0313d03148f35e45858e8ffd7ee0a0c772dc4bc))

- **zigbee2mqtt**: Stop task on restart
  ([`6fea8af`](https://github.com/fhempy/fhempy/commit/6fea8af00f58e2f83117ca1c8051ad06d155c4ad))

### Chores

- Update controls
  ([`d1c2a49`](https://github.com/fhempy/fhempy/commit/d1c2a494555d53e5f434e71f03ca4f578b98c45a))


## v0.1.333 (2022-05-10)

### Bug Fixes

- **zigbee2mqtt**: Fix stop zigbee2mqtt process
  ([`ab44052`](https://github.com/fhempy/fhempy/commit/ab44052bf25e64fa8d84685c152d43aeb877080a))

### Chores

- Update controls
  ([`9353317`](https://github.com/fhempy/fhempy/commit/9353317fd7a7b3eb26ba398ce77d779fc0d4e751))


## v0.1.332 (2022-05-10)

### Bug Fixes

- **discover_upnp**: Code style improvements
  ([`b0eb47b`](https://github.com/fhempy/fhempy/commit/b0eb47bc0a301581cbc03652366a0654d446df04))

- **fhempy**: Asyncio improvements
  ([`7d2e005`](https://github.com/fhempy/fhempy/commit/7d2e00579b1b3d85ce7004381c0055b1f2ef02b4))

- **fhempy**: Code style improvements
  ([`1c6744c`](https://github.com/fhempy/fhempy/commit/1c6744c3220852f45cf0246492c774640fc9aa33))

- **fhempy**: Import cleanup
  ([`427f826`](https://github.com/fhempy/fhempy/commit/427f8267ae8dcd4a12e376c82e59d33cb5e8b154))

- **fhempy**: Log exit code
  ([`7dee7c8`](https://github.com/fhempy/fhempy/commit/7dee7c8914a420aab8c4c6185d395859c572a6d8))

- **tuya**: Fix usage without api key/secret
  ([`4e716d7`](https://github.com/fhempy/fhempy/commit/4e716d7163b216a1a1555612626fd6c5ee456a1f))

- **zigbee2mqtt**: Code style improvements
  ([`560d061`](https://github.com/fhempy/fhempy/commit/560d06133996aa34bd1cc50b1531845e90cf11b5))

### Chores

- Update controls
  ([`1933aa8`](https://github.com/fhempy/fhempy/commit/1933aa84c840ecb6b0d43031e199f9fc74e82a2e))

- Update controls
  ([`342aee0`](https://github.com/fhempy/fhempy/commit/342aee0ccb1cf53f1cccc6445ca7e1bc839b00c7))


## v0.1.331 (2022-05-09)

### Bug Fixes

- **discover_upnp**: Delete unused variable
  ([`e30f2c6`](https://github.com/fhempy/fhempy/commit/e30f2c692496cc4980f9bd0995654a14f72a2c11))

- **esphome**: Kill instead of terminate
  ([`0040297`](https://github.com/fhempy/fhempy/commit/0040297d934398a3027059c090cac0a31cc908e9))

- **zigbee2mqtt**: Kill instead of terminate
  ([`dbeeb36`](https://github.com/fhempy/fhempy/commit/dbeeb36a77981fe360f70149c97f7b619c0b0ba5))

### Chores

- Update controls
  ([`ba91a3a`](https://github.com/fhempy/fhempy/commit/ba91a3a0b70a08d022ab6453d54a17afbf63671b))


## v0.1.330 (2022-05-09)

### Bug Fixes

- **fhempy**: Better restart/shutdown handling
  ([`4e97c58`](https://github.com/fhempy/fhempy/commit/4e97c58b02573cdee0ee9dd11fee30667abb7ad8))

- **miio**: Fix send_command, sort imports
  ([`737eeef`](https://github.com/fhempy/fhempy/commit/737eeefbbf37f9a263ea4527248834ef351cef3c))

- **tuya**: Import only Cloud, deviceScan
  ([`3f92df2`](https://github.com/fhempy/fhempy/commit/3f92df2412409541f55a70e49d26b1fe0dbc5337))

- **tuya**: Remove unused attributes
  ([`1beab02`](https://github.com/fhempy/fhempy/commit/1beab02553dcee4c265cc49131e1afe93fe0c0b0))

- **tuya**: Sort imports
  ([`1a3acfd`](https://github.com/fhempy/fhempy/commit/1a3acfd020c853e08ad3f8a93915a7682c5b9844))

### Chores

- Update controls
  ([`fc3a649`](https://github.com/fhempy/fhempy/commit/fc3a6498575f44bd55c30bda6cb52a192e0426e3))


## v0.1.329 (2022-05-08)

### Bug Fixes

- **miio**: Fix tuple usage
  ([`d97751a`](https://github.com/fhempy/fhempy/commit/d97751ad8c7c0ca31fc2bce6f7991a14f4f3c6a3))

- **tuya**: Fix tests
  ([`dd9ce3c`](https://github.com/fhempy/fhempy/commit/dd9ce3cda1f98ed73c743051f2ea1abe72d62721))

### Chores

- Update controls
  ([`302ff77`](https://github.com/fhempy/fhempy/commit/302ff777d83f07c98c161e426961cd0aeb7a85d8))


## v0.1.328 (2022-05-08)

### Bug Fixes

- **fhempy**: Fix shutdown again
  ([`6e0e1f1`](https://github.com/fhempy/fhempy/commit/6e0e1f1a4cf13a30803087f2f337dfc3e46728a1))

### Chores

- Update controls
  ([`c3287a0`](https://github.com/fhempy/fhempy/commit/c3287a0eb4c88759e1e748555fe6754467990333))

### Features

- **fhempy**: Log version on startup
  ([`63ecc62`](https://github.com/fhempy/fhempy/commit/63ecc627966b3aaa8647f6eb06e2b6bf1dd51fda))


## v0.1.327 (2022-05-08)

### Bug Fixes

- **fhempy**: Fix shutdown handler
  ([`d246ca8`](https://github.com/fhempy/fhempy/commit/d246ca8cdb7aa44c1a7e7c2b0f17e217b24836dc))

### Chores

- Update controls
  ([`f672002`](https://github.com/fhempy/fhempy/commit/f6720022a62e45f7f14fb9c92ba2b4d8a149aafe))


## v0.1.326 (2022-05-08)

### Bug Fixes

- **esphome**: Call stop_process on Undefine
  ([`8402760`](https://github.com/fhempy/fhempy/commit/84027609c91ff675634165f8c0a25511b32541b1))

- **esphome**: Set proc None when terminated
  ([`81f10b0`](https://github.com/fhempy/fhempy/commit/81f10b0f8c68a0b3ad424201574aa9d2b50c0920))

- **fhempy**: Handle SIGTERM for graceful shutdown
  ([`35dff0a`](https://github.com/fhempy/fhempy/commit/35dff0aac289f97fceb15ceff3f7b51469b2e778))

- **zigbee2mqtt**: Call stop_process on Undefine
  ([`e3626e5`](https://github.com/fhempy/fhempy/commit/e3626e518b171b0610dd0d95f5356a9ac72e7a89))

- **zigbee2mqtt**: Fix blocking calls
  ([`a980bf3`](https://github.com/fhempy/fhempy/commit/a980bf3000341e43ffd83dec9c8b1b4784f971dc))

### Chores

- Update controls
  ([`372e844`](https://github.com/fhempy/fhempy/commit/372e844e13736379a12f82dd1fd0f8259bf46978))


## v0.1.325 (2022-05-08)

### Bug Fixes

- **tuya**: Always use cloud specs when APIKEY and APISECRET is provided
  ([`d9d3812`](https://github.com/fhempy/fhempy/commit/d9d381292fe731fccf4b04a11dcc06dfe0514d7c))

### Chores

- Update controls
  ([`8f73869`](https://github.com/fhempy/fhempy/commit/8f73869796888d17a65dfb08a11d34a511d70aff))


## v0.1.324 (2022-05-08)

### Bug Fixes

- **fusionsolar**: Update takes a bit longer, extend to full 5min + 30s
  ([`79cb26a`](https://github.com/fhempy/fhempy/commit/79cb26a08008f6b30c00598244e0117a39f2b4b6))

### Chores

- Update controls
  ([`704e41f`](https://github.com/fhempy/fhempy/commit/704e41f8bf6c62f561380c4cc12449408776993c))


## v0.1.323 (2022-05-08)

### Bug Fixes

- **tuya**: Fix local found counter
  ([`a8b708c`](https://github.com/fhempy/fhempy/commit/a8b708cfa13d6266966ce27b70cdc98216594dc1))

### Chores

- Update controls
  ([`5b6f315`](https://github.com/fhempy/fhempy/commit/5b6f31520e80e71c165ceb4fba8a80bb6a3ba7ec))


## v0.1.322 (2022-05-08)

### Bug Fixes

- **esphome**: Code style improvements
  ([`f8a091b`](https://github.com/fhempy/fhempy/commit/f8a091be9dd6505c4416217309e1307246b81abc))

- **fusionnsolar**: Code style improvements
  ([`dd01e29`](https://github.com/fhempy/fhempy/commit/dd01e29c433ab4593536060a9d8f829cb452c6d2))

- **fusionsolar**: Fix update interval
  ([`a33dc00`](https://github.com/fhempy/fhempy/commit/a33dc005daf44920d921c4283a824feb859b6eff))

- **tuya**: Code style improvements
  ([`b014060`](https://github.com/fhempy/fhempy/commit/b01406066a0b460ee0d63a011755f96423263a06))

- **tuya_cloud**: Code style improvements
  ([`46c90ca`](https://github.com/fhempy/fhempy/commit/46c90ca41b62a2bd24d46dff20a333bb3ced5f00))

- **wienerlinien**: Code style improvements
  ([`c5207f4`](https://github.com/fhempy/fhempy/commit/c5207f47970d689a7b4ed5c0ee9fa8356072f6fe))

### Chores

- Update controls
  ([`f610b05`](https://github.com/fhempy/fhempy/commit/f610b05ac2cfcda63f03b3354d1012cdffa4ad07))


## v0.1.321 (2022-05-08)

### Bug Fixes

- **fusionsolar**: Delete unused file
  ([`45f7bb8`](https://github.com/fhempy/fhempy/commit/45f7bb8ad4d4ca2882d7c9b4cce0c13dd9a04ad9))

- **fusionsolar**: Fix div/0
  ([`57bbc51`](https://github.com/fhempy/fhempy/commit/57bbc51ad9e51637d70bbba57902aa73ddd3937f))

### Chores

- Update controls
  ([`0d8404e`](https://github.com/fhempy/fhempy/commit/0d8404e1edaf41e84736b0f500fd8e1a0eb914fd))

### Features

- **fusionsolar**: Update on fusionsolar update (every full 5min)
  ([`b338277`](https://github.com/fhempy/fhempy/commit/b338277d1e42e93b681dd8e1344d72d13d97c032))

- **tuya**: Support wifi devices which are not online all the time (e.g. water leak sensor, smoke
  detector, ...)
  ([`035429c`](https://github.com/fhempy/fhempy/commit/035429ceab4508ba94c4e9e2253f2ba736e62bea))


## v0.1.320 (2022-05-07)

### Bug Fixes

- **miio**: Fix tuple type
  ([`4282a99`](https://github.com/fhempy/fhempy/commit/4282a995425efc1940d4a27ca11cd1fd08dac692))

### Chores

- Update controls
  ([`41fa99b`](https://github.com/fhempy/fhempy/commit/41fa99b32c1f92ed0ecc26e0bb48da88ee4e3ee1))


## v0.1.319 (2022-05-07)

### Bug Fixes

- **fhempy**: Wait max 10s for restart
  ([`896d80b`](https://github.com/fhempy/fhempy/commit/896d80bd065e4f3670e0b66df706bc64ccd2fb32))

### Chores

- Update controls
  ([`74b2fe1`](https://github.com/fhempy/fhempy/commit/74b2fe17169b9d4eef51eed30fe2341a354b8e4c))


## v0.1.318 (2022-05-07)

### Chores

- Update controls
  ([`f338b0d`](https://github.com/fhempy/fhempy/commit/f338b0d24a20ca75db181d92c60416b5a68259b2))

### Features

- **fusionsolar**: Add daily_self_use_solar_ratio reading
  ([`4abd020`](https://github.com/fhempy/fhempy/commit/4abd02016a99e319afcb04ab0c99fe3668a255ff))


## v0.1.317 (2022-05-07)

### Bug Fixes

- **fusionsolar**: Fix daily_self_use_ratio
  ([`84ea1e0`](https://github.com/fhempy/fhempy/commit/84ea1e0ab36a2a66a5e6caabe86c9aff92ed71d4))

### Chores

- Update controls
  ([`29d4111`](https://github.com/fhempy/fhempy/commit/29d41115f85fdde1f92d5f3b7db8e77ba96f602d))


## v0.1.316 (2022-05-07)

### Bug Fixes

- **fusionsolar**: Small fixes
  ([`cdbd06c`](https://github.com/fhempy/fhempy/commit/cdbd06ced4a2bcfedd43dd70fce916a4cab30ea9))

### Chores

- Update controls
  ([`3316a52`](https://github.com/fhempy/fhempy/commit/3316a52ca5b4a9bd3130a13d62592018928ec76f))


## v0.1.315 (2022-05-07)

### Chores

- Update controls
  ([`b2468af`](https://github.com/fhempy/fhempy/commit/b2468af3fdfac6941c0164b12578d676a2501cf4))

### Features

- **fusionsolar**: Add further readings
  ([`f3432af`](https://github.com/fhempy/fhempy/commit/f3432af9b8bbfa9708747680b91adac1eaf6a0b7))


## v0.1.314 (2022-05-07)

### Bug Fixes

- **fusionsolar**: Fix define
  ([`f421b51`](https://github.com/fhempy/fhempy/commit/f421b51e741e7e042e4dd38906c515ad7fd56191))

### Chores

- Update controls
  ([`d01e584`](https://github.com/fhempy/fhempy/commit/d01e5842f464d148f066ab1d62f6ebb443967023))


## v0.1.313 (2022-05-07)

### Chores

- Update controls
  ([`4175ffa`](https://github.com/fhempy/fhempy/commit/4175ffa2d057522f970d5ac4d74909b8592eeefb))

### Features

- **fusionsolar**: Breaking: no more kiosk mode, all values are taken from REST API. See README for
  details
  ([`221e88c`](https://github.com/fhempy/fhempy/commit/221e88c67bc6697c4a1f45144a321467b4ca7912))


## v0.1.312 (2022-05-07)

### Bug Fixes

- **fusionsolar**: Fix wrong default region
  ([`bea81bf`](https://github.com/fhempy/fhempy/commit/bea81bf0ea2f84871b34ee1af9aadad8321fc9a6))

### Chores

- Update controls
  ([`4288994`](https://github.com/fhempy/fhempy/commit/4288994918810fecd0dda043a461fe55b333cba6))


## v0.1.311 (2022-05-07)

### Bug Fixes

- **fusionsolar**: Fix from/to_grid_power
  ([`fe7bea1`](https://github.com/fhempy/fhempy/commit/fe7bea111b286e6c3cf8287cbe09f51c9c8ae456))

### Chores

- Update controls
  ([`f0054d8`](https://github.com/fhempy/fhempy/commit/f0054d8f5f77bed9370fc34efe0519234a81de25))


## v0.1.310 (2022-05-07)

### Chores

- Update controls
  ([`ae754cc`](https://github.com/fhempy/fhempy/commit/ae754cc0378766fae37cad9fe14a570e8c4ac5ab))

### Features

- **fusionsolar**: Support from/to_grid, electrical_load, grid_power and inverter_output_power
  ([`3c73b83`](https://github.com/fhempy/fhempy/commit/3c73b8312ae71d9fa74e23d7d9299e40ece61951))


## v0.1.309 (2022-05-06)

### Bug Fixes

- **fhempy**: Fix task exception handling
  ([`81225c1`](https://github.com/fhempy/fhempy/commit/81225c12840754ea691b7d9624c1fd3446babd89))

### Chores

- Update controls
  ([`0b68a64`](https://github.com/fhempy/fhempy/commit/0b68a64c14563fa1940623547f070f199fb9ad43))


## v0.1.308 (2022-05-06)

### Bug Fixes

- **fhempy**: Handle exceptions in asyncio tasks
  ([`6708650`](https://github.com/fhempy/fhempy/commit/670865014807e9aceb636b03f81106fca466ba88))

- **tuya**: Remove unused function
  ([`3b8b785`](https://github.com/fhempy/fhempy/commit/3b8b785d459a815bc9890227a572f554857b8a3a))

### Chores

- Update controls
  ([`7ac1605`](https://github.com/fhempy/fhempy/commit/7ac160520d5e15db404180aabdb8a1984ca213f0))


## v0.1.307 (2022-05-05)

### Bug Fixes

- **tuya**: Get info before connection setup
  ([`fd5edcc`](https://github.com/fhempy/fhempy/commit/fd5edcc20ff04ee7cf7c3f6523168cb7372b0453))

### Chores

- Update controls
  ([`562b56d`](https://github.com/fhempy/fhempy/commit/562b56db31bf3fb6d3c4c9c2ae6527f96ad16e00))


## v0.1.306 (2022-05-03)

### Bug Fixes

- **tuya**: Handle exception
  ([`0b3c77b`](https://github.com/fhempy/fhempy/commit/0b3c77b29caf58aa18257e763664237cac9a36f8))

### Chores

- Update controls
  ([`a4674e8`](https://github.com/fhempy/fhempy/commit/a4674e82c0cb1fa8b94bc2017395889e2268b8d5))


## v0.1.305 (2022-05-02)

### Chores

- Update controls
  ([`292edac`](https://github.com/fhempy/fhempy/commit/292edac97d9cf0846377f1ea1623b26bbd8fb261))

### Features

- **tuya**: Try to support water leak sensor
  ([`b3229d6`](https://github.com/fhempy/fhempy/commit/b3229d6790cfcb73be963490d2f641c374bc02d0))


## v0.1.304 (2022-05-01)

### Bug Fixes

- **nespresso_ble**: Remove unused requirement
  ([`889e582`](https://github.com/fhempy/fhempy/commit/889e582813c225f481db4fbfc5110f263e57cbc3))

### Chores

- Update controls
  ([`5a56457`](https://github.com/fhempy/fhempy/commit/5a56457b4f312ed87c9c036c7d021dd1462ad726))


## v0.1.303 (2022-05-01)

### Bug Fixes

- **fhempy**: Remove Python 3.7 test
  ([`d1c2b7b`](https://github.com/fhempy/fhempy/commit/d1c2b7b2438c4429d05b4c329d8c8c3440f48ad8))

### Chores

- Update controls
  ([`7a3007d`](https://github.com/fhempy/fhempy/commit/7a3007d44a8be7f6e8668efbbaf71e63f41b1603))


## v0.1.302 (2022-05-01)

### Bug Fixes

- **rct_power**: Fix commands
  ([`4efb800`](https://github.com/fhempy/fhempy/commit/4efb8002ab923878c761aabf65e95263c7a44d77))

### Chores

- Update controls
  ([`0ce270c`](https://github.com/fhempy/fhempy/commit/0ce270ceefcc15ef775e4707f8f5d9104caf4924))


## v0.1.301 (2022-05-01)

### Bug Fixes

- **discover_mdns**: Fix exception handling
  ([`f2bb640`](https://github.com/fhempy/fhempy/commit/f2bb6409005b3d7bac9ae6d2db05dbd3f9264ef3))

- **eq3bt**: Fix possible infinite loop
  ([`7c21c2a`](https://github.com/fhempy/fhempy/commit/7c21c2a49bb645a7071259799b22c4c85f96dae5))

- **fhempy**: Code cleanup
  ([`9e123cf`](https://github.com/fhempy/fhempy/commit/9e123cfea795629f8e2c52a6e2e88a93bcb62c2b))

- **fhempy**: Code style fixes
  ([`23db77b`](https://github.com/fhempy/fhempy/commit/23db77bee65481d844c3fc6fcc66f8e43f1050c6))

- **fhempy**: Cryptography 3.4.8
  ([`0bf5665`](https://github.com/fhempy/fhempy/commit/0bf56652a74ad231c4c3b9cbb9b281f68971c44d))

- **fhempy**: Fix exception handling
  ([`db7c74b`](https://github.com/fhempy/fhempy/commit/db7c74b9d9810d4ee3a9b9cdb0e2be4fb2318f59))

- **fhempy**: Fix ssdp stop_search
  ([`5d998d6`](https://github.com/fhempy/fhempy/commit/5d998d65c39c7e262551255d88b67361e0ffb56e))

- **fhempy**: Update cryptography
  ([`52afbf7`](https://github.com/fhempy/fhempy/commit/52afbf71510ad985d156d19941336319032c0fab))

- **gfprobt**: Deactivate not working adjust values
  ([`73c5aae`](https://github.com/fhempy/fhempy/commit/73c5aae511e5e28a4c250e0d45c074e6597ee92c))

- **gfprobt**: Fix invalid type
  ([`93f2873`](https://github.com/fhempy/fhempy/commit/93f28736e577d69e489ce680904c0a596b7fe61f))

- **gfprobt**: Prepare adjust
  ([`51cc4bb`](https://github.com/fhempy/fhempy/commit/51cc4bb5fd369d124a2a3c84ffe639b4a0bf5c8c))

- **gree_climate**: Fix commands
  ([`1f2779a`](https://github.com/fhempy/fhempy/commit/1f2779a9e71954ddddfc53a75272398dcb5e91fd))

- **gree_climate**: Fix function call on error
  ([`0bcedbe`](https://github.com/fhempy/fhempy/commit/0bcedbe75c8b0ab4f062edd2c2448b689826a4c9))

- **gree_climate**: Fix missing off cmd
  ([`fdcb422`](https://github.com/fhempy/fhempy/commit/fdcb422e3c8e473596217ef5bd0656de7ec1521f))

- **gree_climate**: Fix set temperature
  ([`fcc825f`](https://github.com/fhempy/fhempy/commit/fcc825fe177f0bb35163d65473cb76ae32a7525d))

- **gree_climate**: Fix usage
  ([`0023119`](https://github.com/fhempy/fhempy/commit/00231192441a53284e3789a9b540242c8753ee08))

- **gree_climate**: Remove set cmds for scan device
  ([`45c2d2f`](https://github.com/fhempy/fhempy/commit/45c2d2fe1afa5953cb6d6eeb36c55e7cedb06240))

- **helloworld**: Remove unused import
  ([`ebe9245`](https://github.com/fhempy/fhempy/commit/ebe92454e0658c8f420fa6f65c767a22486dc4cf))

- **miio**: Support Tuple data type
  ([`3b8dce5`](https://github.com/fhempy/fhempy/commit/3b8dce51f65a6c0b9f47ea9397ec7ee81162ef65))

- **nefit**: Fix Undefine
  ([`e9b0168`](https://github.com/fhempy/fhempy/commit/e9b016828cc5fb00254d538cc5a11fd2d9925c6d))

- **rct_power**: Fix commands
  ([`5753a35`](https://github.com/fhempy/fhempy/commit/5753a35bc2f67bcb58af0ae6cf8fd0dde570bc97))

- **rct_power**: Fix commands ([#75](https://github.com/fhempy/fhempy/pull/75),
  [`4dbe2f7`](https://github.com/fhempy/fhempy/commit/4dbe2f765040f42e5056c0984b5b8175fb028c8c))

Read/Write: Einen Fehler im Kommentar beseitigt, einen Slider angeglichen, Formatierungsänderung in
  den Kommentaren

- **rct_power**: Fix commands ([#76](https://github.com/fhempy/fhempy/pull/76),
  [`bf88baa`](https://github.com/fhempy/fhempy/commit/bf88baaed7f13a63956baa3e68e7bf91e3e83c36))

- **rct_power**: Remove slider ([#74](https://github.com/fhempy/fhempy/pull/74),
  [`e45006d`](https://github.com/fhempy/fhempy/commit/e45006d7d04fce3768a90830a83492e316ab758e))

- **ring**: Change update order
  ([`75016f6`](https://github.com/fhempy/fhempy/commit/75016f6e263420eb9fb24e58bf529d638d2a05a7))

- **ring**: Fix test
  ([`b637c09`](https://github.com/fhempy/fhempy/commit/b637c092e03f5b233f0b64c34d242c7d1729aa11))

- **ring**: Fix Undefine
  ([`56ceda2`](https://github.com/fhempy/fhempy/commit/56ceda2b38528f89bf63c649d7279e425ffa4b63))

- **ring**: Fix Undefine endless loop
  ([`e1ce34f`](https://github.com/fhempy/fhempy/commit/e1ce34fb1d20757ac4d4a4e4fe566ae0a20388fa))

- **ring**: Show errors in state
  ([`32d2a4b`](https://github.com/fhempy/fhempy/commit/32d2a4b39de821895407157352e6cfb2a79c8ddf))

- **tuya**: Fix create device
  ([`6b4c524`](https://github.com/fhempy/fhempy/commit/6b4c5247dd052ba42f766268b92253c9d1d49561))

- **tuya**: Fix for existing mappings
  ([`1d5d301`](https://github.com/fhempy/fhempy/commit/1d5d301dd69d0cef8b7b84655d01dc325c161375))

- **tuya**: Fix local scan
  ([`6a850d4`](https://github.com/fhempy/fhempy/commit/6a850d4ced3cb3bf573943e9269383ce930ce728))

- **tuya**: Fix local scan
  ([`eed15a2`](https://github.com/fhempy/fhempy/commit/eed15a2198e9c856a95dd052323438e031b401bc))

- **tuya**: Fix tests
  ([`fd7c390`](https://github.com/fhempy/fhempy/commit/fd7c390aece3c7477203c1e78d516a4680a7dbf4))

- **tuya**: Optimize define runtime
  ([`2109d7a`](https://github.com/fhempy/fhempy/commit/2109d7a7273c1ba857b32ee50d5cf9b70b18a3fc))

- **tuya**: Update tuya cloud instructions
  ([`84dd50c`](https://github.com/fhempy/fhempy/commit/84dd50cce90cb990ac727459a5e263c74d26bd8b))

- **tuya_cloud**: Update README link
  ([`507ffb0`](https://github.com/fhempy/fhempy/commit/507ffb038daa1e033f2b80293a39dab40a5c8ddc))

### Chores

- Update controls
  ([`15ec021`](https://github.com/fhempy/fhempy/commit/15ec021b1eb440f3b95072b5bee0c26a35c458e6))

- Update controls
  ([`9503134`](https://github.com/fhempy/fhempy/commit/950313473468826e1713464e78898730f04b36cf))

- Update controls
  ([`e9c1d92`](https://github.com/fhempy/fhempy/commit/e9c1d92c581aabaa0e412693523a46e824c797c9))

- Update controls
  ([`d95c829`](https://github.com/fhempy/fhempy/commit/d95c8292cc1321e92498979529ba7e3a417d3159))

- Update controls
  ([`e6f2cff`](https://github.com/fhempy/fhempy/commit/e6f2cff51fa012435166c656f5c802f92e129ba0))

- Update controls
  ([`cdc18c6`](https://github.com/fhempy/fhempy/commit/cdc18c6366e18e6fce3aaed69c23fdb5a522fe84))

- Update controls
  ([`3d79674`](https://github.com/fhempy/fhempy/commit/3d796746c01b7759242a3a06ba57a3a34b8c02c6))

- Update controls
  ([`6bee800`](https://github.com/fhempy/fhempy/commit/6bee8005a70e56feea11da3db104ce189734cf6a))

- Update controls
  ([`c1d7b7a`](https://github.com/fhempy/fhempy/commit/c1d7b7a37fa8cb771a0edbc799f2809c3bfe3bc9))

- Update controls
  ([`7b6c1ee`](https://github.com/fhempy/fhempy/commit/7b6c1ee1aecdeee2c29cb1ad1b520094bc9849e9))

- Update controls
  ([`f37f26c`](https://github.com/fhempy/fhempy/commit/f37f26cc885a686e7f3f187968443d7f0ea16cfa))

- Update controls
  ([`12e9f7c`](https://github.com/fhempy/fhempy/commit/12e9f7ce5985678c019490ab2fc5e0d585e37e65))

- Update controls
  ([`8cddfd7`](https://github.com/fhempy/fhempy/commit/8cddfd76ca714a8a047459e69728d623526a63d4))

- Update controls
  ([`68ccd1a`](https://github.com/fhempy/fhempy/commit/68ccd1a2d87c0d6b9893a183382913ca89fa5e15))

- Update controls
  ([`3855ac0`](https://github.com/fhempy/fhempy/commit/3855ac0e5115be016d83e65da8a55a640f53b6e4))

- Update controls
  ([`09a7b48`](https://github.com/fhempy/fhempy/commit/09a7b485f0de373fbd762568582dc15e8e17c4c2))

- Update controls
  ([`36c3255`](https://github.com/fhempy/fhempy/commit/36c3255974b116e756924acffe0932cb2e31af4d))

- Update controls
  ([`20cf55d`](https://github.com/fhempy/fhempy/commit/20cf55daa5d9b650b05666622eec9e72b17c22f3))

- Update controls
  ([`c8f9d02`](https://github.com/fhempy/fhempy/commit/c8f9d02e541eed4d8c8ef07c95e02eaa27a3cbfa))

- Update controls
  ([`7c9de04`](https://github.com/fhempy/fhempy/commit/7c9de04531b20dee3a6ee7b43aa0b9fbe38dfdba))

- Update controls
  ([`7f735b9`](https://github.com/fhempy/fhempy/commit/7f735b9ab5bd4a7d50a5a61a419f4ed6d5806ef7))

- Update controls
  ([`6245498`](https://github.com/fhempy/fhempy/commit/62454986110a25488ce4ab8fd5efe6db08a38c98))

- Update controls
  ([`6e14a4e`](https://github.com/fhempy/fhempy/commit/6e14a4e0925afeea9a3a9055ce5f72d29322ca50))

- Update controls
  ([`80115e1`](https://github.com/fhempy/fhempy/commit/80115e1cdbd4e93378406c7fe2935f4be9cb86ec))

- Update controls
  ([`23630d7`](https://github.com/fhempy/fhempy/commit/23630d75afe860fcebc513bc8bd657826c77eb6d))

- Update controls
  ([`45c7715`](https://github.com/fhempy/fhempy/commit/45c7715ec541b96993491d0b1c520dd7a0f4242d))

- Update controls
  ([`8a9c0b0`](https://github.com/fhempy/fhempy/commit/8a9c0b08d457dd38e39da65c70e4d09ed24bbfd7))

- Update controls
  ([`0058ee8`](https://github.com/fhempy/fhempy/commit/0058ee8064b516b4c38bf8bff2ffe02691799d32))

- Update controls
  ([`b4b58d7`](https://github.com/fhempy/fhempy/commit/b4b58d75d085992e889f0427ab4fb623eef505dd))

- Update controls
  ([`a2ae209`](https://github.com/fhempy/fhempy/commit/a2ae2093eb099d059d5ce575f64d9906f33f05ac))

- Update test actions
  ([`4642379`](https://github.com/fhempy/fhempy/commit/4642379aae33613cd068117c581a69bc1d99bd4f))

- Update tuya readme
  ([`e88275a`](https://github.com/fhempy/fhempy/commit/e88275abdb5485f8ece48c5ca7fce6a8b93c9f24))

### Features

- **erelax_vaillant**: Use vaillant-netatmo-api
  ([`f138b6b`](https://github.com/fhempy/fhempy/commit/f138b6b1a9e852a70ba545a1afb5a11224c8842c))

- **esphome**: Update to 2022.3.1
  ([`3abba2f`](https://github.com/fhempy/fhempy/commit/3abba2f6b02c52a252b5705b6d0226a121c2e4cd))

- **esphome**: Update to 2022.4.0
  ([`59683c2`](https://github.com/fhempy/fhempy/commit/59683c2f7c0bc125334320ae0dfa8ae198cbafa7))

- **gfprobt**: Prepare adjust
  ([`115fc60`](https://github.com/fhempy/fhempy/commit/115fc6060a78d3949dd2d5a022429b2dac0f1219))

- **gree_climate**: Add to readme
  ([`7ed6b1e`](https://github.com/fhempy/fhempy/commit/7ed6b1eae89690f2576115c396eb4e8fb8ac70da))

- **gree_climate**: First release
  ([`c526e10`](https://github.com/fhempy/fhempy/commit/c526e10a6e38d07793ffc0d3584730c763528a1c))

- **rct_power**: Further readings and commands ([#72](https://github.com/fhempy/fhempy/pull/72),
  [`85981f4`](https://github.com/fhempy/fhempy/commit/85981f430b18c7d2821861ce1af014a231c9002d))

- **rct_power**: Update commands ([#71](https://github.com/fhempy/fhempy/pull/71),
  [`ee8ea0d`](https://github.com/fhempy/fhempy/commit/ee8ea0d5b8aa3622a9aec43f24090aef1fa48d27))

-Update of address of battery soc limits. Old values were from a wrong module in the inverter
  -Update of address of battery current limits. Old values were not writable

- **rct_power**: Update help ([#73](https://github.com/fhempy/fhempy/pull/73),
  [`b67e0a6`](https://github.com/fhempy/fhempy/commit/b67e0a606a8abaacf19ac1c529ee23def8746fbd))

- **tuya**: Add info readings
  ([`f1817ad`](https://github.com/fhempy/fhempy/commit/f1817ada60d07a83f1274b38f240694298d929b4))

- **tuya**: Support tuya local real-time updates
  ([`9104867`](https://github.com/fhempy/fhempy/commit/9104867f51edb1a22ec3d8d34ff0dda4fbabfaf6))


## v0.1.272 (2022-04-10)

### Bug Fixes

- **ble_monitor**: Code structure changes
  ([`aa6e14f`](https://github.com/fhempy/fhempy/commit/aa6e14f4b673d98b998df761678e3cfa995eb0da))

- **ble_monitor**: Fix codestyle
  ([`9c8e691`](https://github.com/fhempy/fhempy/commit/9c8e6919fbbe8e8aa0e811ca28d160e9ba4a664c))

- **ble_monitor**: Fix possible unregister error
  ([`264f1fb`](https://github.com/fhempy/fhempy/commit/264f1fb50f55fa0296d9aeca1fe45c385d952a11))

- **ble_monitor**: Make it working
  ([`dec3186`](https://github.com/fhempy/fhempy/commit/dec31860d40b545cb3b6ad328c08e0344e858d44))

- **ble_monitor**: Remove unneeded function
  ([`206d62e`](https://github.com/fhempy/fhempy/commit/206d62ec888b15564750908b029ca52ac426cbc4))

- **ble_monitor**: Support more devs with same mac
  ([`2c18861`](https://github.com/fhempy/fhempy/commit/2c18861934fa83908bbefae0901922a98899ffe5))

- **ble_monitor**: Update readme
  ([`dc82d3d`](https://github.com/fhempy/fhempy/commit/dc82d3d9d9e88ec1286cdbb4ba1d4ad0ae6be025))

- **ble_monitor**: Working again
  ([`5399399`](https://github.com/fhempy/fhempy/commit/5399399b8ad45350d83a52dc74ef8343f6bbeba1))

- **esphome**: Fix esphome start
  ([`e4c1697`](https://github.com/fhempy/fhempy/commit/e4c1697cc62aa4734c2ca5879a35207889e641e7))

- **fhempy**: Add python version check to perl code
  ([`2452f37`](https://github.com/fhempy/fhempy/commit/2452f37fa7a0312fb480d8b078dd06b22d6b1b02))

- **fhempy**: Do not call set_attr on define
  ([`f32f12f`](https://github.com/fhempy/fhempy/commit/f32f12ff173b410492c4184b48085373046163e1))

- **fhempy**: Downgrade requests to fix errors
  ([`82a5eb5`](https://github.com/fhempy/fhempy/commit/82a5eb566601a1e18118914cf8c65fb5ab596027))

- **fhempy**: Fix installation errors
  ([`b3dfa34`](https://github.com/fhempy/fhempy/commit/b3dfa3446dceb2cce4d7be5a9c3c06d564f1b19e))

- **fhempy**: Fix IODev missing when disconnected
  ([`9244dd3`](https://github.com/fhempy/fhempy/commit/9244dd366b137cb5270fe24eadf44b49b21b20a3))

- **fhempy**: Fix port parameter
  ([`1f55020`](https://github.com/fhempy/fhempy/commit/1f5502006678b2161fd6ee7393541bd5a3f91a88))

- **fhempy**: Fix python version error handling
  ([`f9c1d89`](https://github.com/fhempy/fhempy/commit/f9c1d899ac312d3e70a5c4d3dffa21124f91d407))

- **fhempy**: Fix quotes
  ([`934a344`](https://github.com/fhempy/fhempy/commit/934a344d5cfc10479799e73434bf6bf8440be466))

- **fhempy**: Fix reading
  ([`5bbba76`](https://github.com/fhempy/fhempy/commit/5bbba76743abe5ec6089fc603ed134001b4d8841))

- **fhempy**: Fix readme processing
  ([`df9d48d`](https://github.com/fhempy/fhempy/commit/df9d48d1055562627c2492335ce28bba73abcad3))

- **fhempy**: Fix restart
  ([`04ac131`](https://github.com/fhempy/fhempy/commit/04ac13107deda0eb044daba1dbf98ad2960b8dba))

- **fhempy**: Fix sartup
  ([`5d23162`](https://github.com/fhempy/fhempy/commit/5d2316218912c8e51cbd970a0f3de3c13d85e255))

- **fhempy**: Fix startup
  ([`2145a4d`](https://github.com/fhempy/fhempy/commit/2145a4d5fc6fbc4731025625d1b081f389735842))

- **fhempy**: Keep disconnected state for bindings
  ([`4f6621c`](https://github.com/fhempy/fhempy/commit/4f6621c2b38eeb5572bddb4cbf96549f4cbd8c8b))

- **fhempy**: Python reading font correction
  ([`3284f3c`](https://github.com/fhempy/fhempy/commit/3284f3c332bef010dd00dad409fe69c00e09a80e))

- **fhempy**: Replace \n in help text
  ([`7a02515`](https://github.com/fhempy/fhempy/commit/7a02515a1f73b8a6e4aaca23baa05d08090b59a5))

- **fhempy**: Use fhempy instead of PythonModule
  ([`8d8abb4`](https://github.com/fhempy/fhempy/commit/8d8abb485286945156d60b77f6ee6f128ee0e46d))

- **fusionsolar**: Fix usage
  ([`76e4858`](https://github.com/fhempy/fhempy/commit/76e485828b35179dd5bd8de11700c7e2e3e806c0))

- **miio**: Fix error when no helptext available
  ([`e22c55c`](https://github.com/fhempy/fhempy/commit/e22c55cf8654791895f6b220b349f1044a9c008b))

- **miio**: Fixes for new library
  ([`edeab1f`](https://github.com/fhempy/fhempy/commit/edeab1f7ecc437fc017e474fb4304cf0f889d488))

- **miscale**: Fix missing method
  ([`dbb4c3a`](https://github.com/fhempy/fhempy/commit/dbb4c3a29b6faccf9466ed261e0a913bdef0f574))

- **miscale**: Fix usage
  ([`2492790`](https://github.com/fhempy/fhempy/commit/2492790f803f5455403048dd3cfa89e6a2deb1d5))

- **miscale**: Working version
  ([`e30988a`](https://github.com/fhempy/fhempy/commit/e30988adc9e2e488617f93b2441bd9e3cfd38abe))

- **rct_power**: Use textfield for set *_soc_target
  ([`ba9a923`](https://github.com/fhempy/fhempy/commit/ba9a92370159b35c33f87778c977173a5915f941))

- **ring**: Fix Undefine?
  ([`c6d9d6a`](https://github.com/fhempy/fhempy/commit/c6d9d6af60297eba29800ccb8ce1df5e6114b5b1))

- **seatconnect**: Fix Seatconnect Login ([#67](https://github.com/fhempy/fhempy/pull/67),
  [`d67cce0`](https://github.com/fhempy/fhempy/commit/d67cce057f73e6e91f731fc2196abc14d0e8feef))

- **tuya_cloud**: Fix circular import
  ([`48b0d5d`](https://github.com/fhempy/fhempy/commit/48b0d5dfe7a48219af74d0379e1ce4d553b57523))

- **tuya_cloud**: Fix logging
  ([`f384975`](https://github.com/fhempy/fhempy/commit/f38497553e662633c139b7825fe3c047b0bf932f))

- **tuya_cloud**: Try to fix circular import
  ([`7187a88`](https://github.com/fhempy/fhempy/commit/7187a88bf401c531419cda3bbe2251f66ff783fa))

- **tuya_cloud**: Try to fix circular import
  ([`d5cf08f`](https://github.com/fhempy/fhempy/commit/d5cf08faeabee835432fec80c6eb2a4406caf8d3))

- **xiaomi_gateway3**: Fix disable
  ([`16830d1`](https://github.com/fhempy/fhempy/commit/16830d1ae68a1da82cb1a7454d9bef6beb4c3947))

- **xiaomi_gateway3**: Fix disable
  ([`591612d`](https://github.com/fhempy/fhempy/commit/591612de340b4ed7e0162e441dddbc817dcb7086))

- **xiaomi_gateway3**: Support disable
  ([`1b2a59c`](https://github.com/fhempy/fhempy/commit/1b2a59c7488c7c3e0047e8a3b3a2433c94e81f16))

- **zigbee2mqtt**: Fix restart
  ([`54545c2`](https://github.com/fhempy/fhempy/commit/54545c2b1935c7cc7f14ec9961188101fe540846))

- **zigbee2mqtt**: Fix restart
  ([`d36bea4`](https://github.com/fhempy/fhempy/commit/d36bea4249350ea493757406328602f1b8e7a400))

- **zigbee2mqtt**: Fix weblink
  ([`ca6c105`](https://github.com/fhempy/fhempy/commit/ca6c105ed6140a7d308a69c5f98cf29abd0996ec))

### Chores

- Fix version
  ([`0e741bc`](https://github.com/fhempy/fhempy/commit/0e741bcaf70dd640df1021299ffdfd3ad0129738))

- Update controls
  ([`0f7c5fe`](https://github.com/fhempy/fhempy/commit/0f7c5fee1c0ccf25236e03fc11d7685df19b4f6f))

- Update controls
  ([`c66a753`](https://github.com/fhempy/fhempy/commit/c66a75336f61eef939ca8ee1dcb1740dae31fd59))

- Update controls
  ([`5bcea05`](https://github.com/fhempy/fhempy/commit/5bcea052d3b34dfb64fb51d265682d762b98bad5))

- Update controls
  ([`e856946`](https://github.com/fhempy/fhempy/commit/e856946361f1e05eab094a718ce24f3e29b91dcb))

- Update controls
  ([`1604526`](https://github.com/fhempy/fhempy/commit/16045267987db64506ae2fff7de62aa02e1850d2))

- Update controls
  ([`3813297`](https://github.com/fhempy/fhempy/commit/3813297d3f33d1c0a3b3a7f8edb1ab6cfd433fd0))

- Update controls
  ([`42dfeba`](https://github.com/fhempy/fhempy/commit/42dfeba959af473babb24d607223c6cf31ea93cd))

- Update controls
  ([`7ef5be9`](https://github.com/fhempy/fhempy/commit/7ef5be9755fd624b1835672e2ad3d0980a139f9b))

- Update controls
  ([`fe0f1be`](https://github.com/fhempy/fhempy/commit/fe0f1befe1c6b42a741b007289a1cce4fbf88fda))

- Update controls
  ([`bb1815f`](https://github.com/fhempy/fhempy/commit/bb1815f400ee08580f7176d4050f0b4d33b82521))

- Update controls
  ([`bf19bdb`](https://github.com/fhempy/fhempy/commit/bf19bdbce049e252ab6d55d7792fc5eb5521d276))

- Update controls
  ([`cd80ef1`](https://github.com/fhempy/fhempy/commit/cd80ef19d24ca5b5601350e686175455b5315fa8))

- Update controls
  ([`dd3b8f0`](https://github.com/fhempy/fhempy/commit/dd3b8f0e76c0c5e105b43300a7e2a0c4f9c4d5cd))

- Update controls
  ([`550e949`](https://github.com/fhempy/fhempy/commit/550e949173ac187b434df40929ed85c2cb25d1c7))

- Update controls
  ([`07861d4`](https://github.com/fhempy/fhempy/commit/07861d4bb8241da30769a8e511ce6412adcaea48))

- Update controls
  ([`48bd50d`](https://github.com/fhempy/fhempy/commit/48bd50d9cc63bcb770e1e4444c41c73f11d237aa))

- Update controls
  ([`bd512d9`](https://github.com/fhempy/fhempy/commit/bd512d97238e38ea1be01a425c6aab70ff98fcd8))

- Update controls
  ([`484dcde`](https://github.com/fhempy/fhempy/commit/484dcde9d56da4d47e4786e21aec72f7d0b81982))

- Update controls
  ([`bf86f4f`](https://github.com/fhempy/fhempy/commit/bf86f4f21ee88c54f0a9c6cfb59cd988cc2589d7))

- Update controls
  ([`d14642f`](https://github.com/fhempy/fhempy/commit/d14642f87bc78118d42f299bdc627ce321d91acc))

- Update controls
  ([`2edc20b`](https://github.com/fhempy/fhempy/commit/2edc20bdb57117c82258bfe595e1d864fc3d495e))

- Update controls
  ([`7163851`](https://github.com/fhempy/fhempy/commit/7163851d879a6803830589019facf7d6a2ca837a))

- Update controls
  ([`4aea9eb`](https://github.com/fhempy/fhempy/commit/4aea9eb1f85e0a8029e34b74188ebc07411b5a13))

- Update controls
  ([`499ca45`](https://github.com/fhempy/fhempy/commit/499ca459df244e3e607bf8129beb85d21c6c06fe))

- Update controls
  ([`0c969af`](https://github.com/fhempy/fhempy/commit/0c969af3fbacaabbdaa97b3091c8a410878f30aa))

- Update controls
  ([`0258fe0`](https://github.com/fhempy/fhempy/commit/0258fe0ceee0a8a555409dfe854393e1d53f793f))

- Update controls
  ([`1161c59`](https://github.com/fhempy/fhempy/commit/1161c5970ab790b15348ec9d2d2adc83c04280a3))

- Update controls
  ([`562fd61`](https://github.com/fhempy/fhempy/commit/562fd61b29559287cfe1a8666db636d044f71bcc))

- Update controls
  ([`1d4c65c`](https://github.com/fhempy/fhempy/commit/1d4c65c4973c29e3834e689386d1ff2aa9bb9ffa))

- Update controls
  ([`8712f8b`](https://github.com/fhempy/fhempy/commit/8712f8b2e39f4218188db6781cc8d1229c3dae15))

- Update controls
  ([`4f2d4e9`](https://github.com/fhempy/fhempy/commit/4f2d4e95ea066c01c5db9e0385f01b0a54a7531f))

- Update controls
  ([`ef42630`](https://github.com/fhempy/fhempy/commit/ef4263012a3f9fafa04c81f1765b418b6edf0820))

- Update controls
  ([`d992cb8`](https://github.com/fhempy/fhempy/commit/d992cb89fedfec31105d19b787114442992fb84a))

- Update controls
  ([`5a2309c`](https://github.com/fhempy/fhempy/commit/5a2309c25e8af0f41e0c4761d75433e0b543d70e))

- Update controls
  ([`98f3b02`](https://github.com/fhempy/fhempy/commit/98f3b02c44c394114d866c2ae3fa0d9f546cd698))

- Update controls
  ([`8d21d47`](https://github.com/fhempy/fhempy/commit/8d21d474408b01e0bf119faf7dc4aef7987a6a8e))

- Update controls
  ([`ea99be2`](https://github.com/fhempy/fhempy/commit/ea99be24e8a4683162705dc77ab6265776623578))

- Update controls
  ([`4dc5dee`](https://github.com/fhempy/fhempy/commit/4dc5deebd33245ca2f1d15e65b373bb117962146))

- Update controls
  ([`b64397a`](https://github.com/fhempy/fhempy/commit/b64397a9a2d41288ee680370d74cb2268c4d0f80))

- Update controls
  ([`e68b55f`](https://github.com/fhempy/fhempy/commit/e68b55f0a4b2b0fa0c026a80f50b6c532b675e0f))

- Update controls
  ([`edbb47c`](https://github.com/fhempy/fhempy/commit/edbb47c8ee58bf3c90befc84a26d44f220b1aea0))

- Update controls
  ([`fb4d1fa`](https://github.com/fhempy/fhempy/commit/fb4d1fa5d68b622a38123b4c032f3563f1b286b4))

### Features

- **ble_monitor**: First working release
  ([`24eb78e`](https://github.com/fhempy/fhempy/commit/24eb78e3328bea123a1c17c75d404373ef526a9a))

- **ble_monitor**: Prepare ble_monitor
  ([`c6098fa`](https://github.com/fhempy/fhempy/commit/c6098faf16fe140631c470a1e72d3def6eeae07d))

- **ble_monitor**: Support encryption key attr
  ([`cdd1521`](https://github.com/fhempy/fhempy/commit/cdd1521c5fe0d6d23792c7b7283d2ecff0c1fdd9))

- **fhempy**: Add ble_monitor, miscale
  ([`819e678`](https://github.com/fhempy/fhempy/commit/819e6789a2d141287daa6f6a10b865013f27c5ce))

- **fhempy**: Add fusionsolar
  ([`a449c5e`](https://github.com/fhempy/fhempy/commit/a449c5e22b632f8a486a9d17a7e5dc8c7707cda6))

- **fhempy**: Add more info about peer
  ([`54c320d`](https://github.com/fhempy/fhempy/commit/54c320d050cb2ce200b39a405ac413350d28603c))

- **fhempy**: No more BETA
  ([`bac69fc`](https://github.com/fhempy/fhempy/commit/bac69fc659dbcc5224d907d867bc5d7424eae278))

- **fhempy**: Support datetime for readings
  ([`3a9cf74`](https://github.com/fhempy/fhempy/commit/3a9cf740b946d80bf9673a04d98c3ed21301bf03))

- **fhempy**: Support git+https requirements
  ([`7987489`](https://github.com/fhempy/fhempy/commit/7987489abbaf31cfc9b8bd2305609e4e460f39c7))

- **fusionsolar**: Get data from fusionsolar kiosk
  ([`85f1a1f`](https://github.com/fhempy/fhempy/commit/85f1a1fc3dc98c21ecaca66a70ef5950531b8266))

- **meross**: Support mod100
  ([`6c0b7e2`](https://github.com/fhempy/fhempy/commit/6c0b7e2a94e29299d54104592d11acdad6c8fbcd))

- **miio**: Update lib
  ([`828bcec`](https://github.com/fhempy/fhempy/commit/828bcec59e385d242cf1cf4c0c69c7e5dabcf44a))

- **miscale**: Support miscale
  ([`b9dc4d6`](https://github.com/fhempy/fhempy/commit/b9dc4d698d9df2dc88e7fb888df3157ffd9d6509))

- **rct_power**: Add min_soc_maint_charge
  ([`7695d8e`](https://github.com/fhempy/fhempy/commit/7695d8eb1129d0fe0ca505c62f9b28b79cdbf1f0))

- **rct_power**: Support ext_power_reduction
  ([`3d72be9`](https://github.com/fhempy/fhempy/commit/3d72be98c9d6348413f32086aeea2c184b8516dc))

- **rct_power**: Support max_(dis)charge_current
  ([`0612cae`](https://github.com/fhempy/fhempy/commit/0612cae475e10e54da7f428cd14f104fcc267e47))

- **rct_power**: Support max_power_ac
  ([`f4f6d8c`](https://github.com/fhempy/fhempy/commit/f4f6d8c89792ed3c4e8e2b84a0dc4d92f0a1081f))

- **xiaomi_gateway3**: Support ble smoke detector
  ([`3dee86f`](https://github.com/fhempy/fhempy/commit/3dee86f38fd2550fc0f30b88cccfbe8c79cfc832))

- **zigbee2mqtt**: First release
  ([`ac1cd73`](https://github.com/fhempy/fhempy/commit/ac1cd73555f2edf0b0d34baa68e77a545377aa42))

- **zigbee2mqtt**: First working release
  ([`8f9d26a`](https://github.com/fhempy/fhempy/commit/8f9d26a503966edef49950d62c2b26e3350fc531))

- **zigbee2mqtt**: Prepare zigbee2mqtt
  ([`9810678`](https://github.com/fhempy/fhempy/commit/98106780b9699a7be17ba713b79e188402d94c55))


## v0.1.233 (2022-02-13)

### Bug Fixes

- **meross**: Remove stopped state
  ([`450fbf4`](https://github.com/fhempy/fhempy/commit/450fbf4ec7d412a08e86c8173ce0933212fdd945))

- **rct_power**: Fix display_brightness
  ([`89c8d92`](https://github.com/fhempy/fhempy/commit/89c8d92b3ce3e1db89cd909d1a97fc3b6a918e1d))

- **rct_power**: Fix function call
  ([`995c6ba`](https://github.com/fhempy/fhempy/commit/995c6ba5d9ab78c906ff2c7d320e46ea122f1b73))

- **rct_power**: Fix set *_soc_target
  ([`f867b78`](https://github.com/fhempy/fhempy/commit/f867b7882ea37441e91ee0ace3760e3f74720946))

- **skodaconnect**: Fix login
  ([`d3a92df`](https://github.com/fhempy/fhempy/commit/d3a92df885c40d5a500bfc640cef191c5e2a6124))

### Chores

- Update controls
  ([`dae639b`](https://github.com/fhempy/fhempy/commit/dae639b7c875a774f5158a31ae76b521a271543d))

- Update controls
  ([`35ecf0b`](https://github.com/fhempy/fhempy/commit/35ecf0b55ad4c86b9c4d2295a9ff13ca793fe6d6))

- Update controls
  ([`36e20d2`](https://github.com/fhempy/fhempy/commit/36e20d2ebceb3abbb09025fa890f7b5a1ed86e77))

- Update controls
  ([`cc19d33`](https://github.com/fhempy/fhempy/commit/cc19d334b5871f23409d00e6d171a0c9b78f260e))

- Update controls
  ([`8ddea26`](https://github.com/fhempy/fhempy/commit/8ddea265e7de1a462973e30c7d4a9985a3e0dc69))

- Update controls
  ([`dd802c4`](https://github.com/fhempy/fhempy/commit/dd802c480e9cc0b385bdd79bd9c1916eb18a4fc5))

### Features

- **rct_power**: Further set functions
  ([`27812d0`](https://github.com/fhempy/fhempy/commit/27812d066ee58689aab681b066180705f5805b5d))

- **rct_power**: Support disable/update_readings
  ([`f511879`](https://github.com/fhempy/fhempy/commit/f51187962b5357406e97fabe24e7203d85faaa2f))


## v0.1.227 (2022-02-12)

### Chores

- Update controls
  ([`37bf694`](https://github.com/fhempy/fhempy/commit/37bf6949c9edae15a7bb15765747af4e7ef08a2e))

### Features

- **rct_power**: Support display brightness
  ([`533954a`](https://github.com/fhempy/fhempy/commit/533954ac61b9fa84ce07a1edc692c712ff3d2a70))


## v0.1.226 (2022-02-11)

### Bug Fixes

- **fhempy**: Change fhempy_remote to _peer
  ([`570afc8`](https://github.com/fhempy/fhempy/commit/570afc8d469e2e498b1320928f359fa52628d2db))

- **fhempy**: Fix fhempy_log error msg
  ([`da0f71c`](https://github.com/fhempy/fhempy/commit/da0f71c9d1230c4cc83980711797f42a6d84a3ae))

- **fhempy**: Fix naming
  ([`b9c9cf1`](https://github.com/fhempy/fhempy/commit/b9c9cf1fa3562fe24d8c4601a9520c565f1bb09c))

- **fhempy**: Fix utf8 issues
  ([`36383c5`](https://github.com/fhempy/fhempy/commit/36383c5141a7ed48e386c73dfac9074bb1b3d28d))

- **helloworld**: Add README
  ([`7f12567`](https://github.com/fhempy/fhempy/commit/7f12567ab7a5e84adeab4dfb5395e76bdc38011f))

- **meross**: Fix stop
  ([`b22b7a0`](https://github.com/fhempy/fhempy/commit/b22b7a0d232b0312aeb8eb62974f0dfdcd020fe6))

- **nefit**: Change default interval to 900s
  ([`48a69e8`](https://github.com/fhempy/fhempy/commit/48a69e8cd819fe443a7e5ff2ef5e432e8972827f))

- **nefit**: Fix system_pressure
  ([`1804780`](https://github.com/fhempy/fhempy/commit/1804780e585ca796277346d57da87810f9ec1349))

- **nefit**: Update dayassunday readings asap
  ([`9f55182`](https://github.com/fhempy/fhempy/commit/9f55182cd8231bf397d824b43cfeff0b36ab6111))

- **rct_power**: Change interval to 10s, fix state
  ([`72dced8`](https://github.com/fhempy/fhempy/commit/72dced8eb70b4082a317254b9be6eac35d608c2e))

- **rct_power**: Support json/array format
  ([`c282ac9`](https://github.com/fhempy/fhempy/commit/c282ac979ee79e53a08593b169619b046b86f362))

- **ring**: Fix circular import?
  ([`a061667`](https://github.com/fhempy/fhempy/commit/a061667c55ec1e58d57ef0bd2ed6452a2acf0c0c))

- **skodaconnect**: Update Base Lib ([#64](https://github.com/fhempy/fhempy/pull/64),
  [`c1eefd4`](https://github.com/fhempy/fhempy/commit/c1eefd4dd91c5563453b14469b2a41777208afda))

- **skodaconnect**: Update Base Lib ([#65](https://github.com/fhempy/fhempy/pull/65),
  [`7ef4a13`](https://github.com/fhempy/fhempy/commit/7ef4a13358312ef14f764d5f81e754fc47732dcf))

Fixed timestamps for requests in Base Lib

- **skodaconnect**: Update manifest.json ([#60](https://github.com/fhempy/fhempy/pull/60),
  [`df00380`](https://github.com/fhempy/fhempy/commit/df0038006fece2eee2ff176255d1113a09037633))

Update Base-Lib to 1.1.14 due to change of login form

- **tuya_cloud**: Add pulsar activation error msg
  ([`faab929`](https://github.com/fhempy/fhempy/commit/faab92932949a2eea85414704397d50aa8270e4b))

- **xiaomi_gateway3**: Fix ble devices
  ([`3c100d9`](https://github.com/fhempy/fhempy/commit/3c100d990ae16ddd2af94508c89545dd735414a7))

- **xiaomi_gateway3**: Fix BT devices
  ([`81f8aea`](https://github.com/fhempy/fhempy/commit/81f8aea5ffc16f55a239a3579c15ca5b1fc9b547))

- **xiaomi_gateway3**: Fix BT devices
  ([`be7b30d`](https://github.com/fhempy/fhempy/commit/be7b30d6117c77b0c8e9d6fcfce995d7a619bfca))

- **xiaomi_gateway3**: Fix dict changed during iter
  ([`8c5bd74`](https://github.com/fhempy/fhempy/commit/8c5bd74e3262d60b9afbe3af472c1b3944c92d54))

### Chores

- Readme fixes
  ([`ecd1c81`](https://github.com/fhempy/fhempy/commit/ecd1c81da95287d49c650d00f103d2e6b1773555))

- Update controls
  ([`df4b634`](https://github.com/fhempy/fhempy/commit/df4b6343c4f78a327248c512e34190cc4d0939cf))

- Update controls
  ([`6e5a9b9`](https://github.com/fhempy/fhempy/commit/6e5a9b9e95ee224be3923b4bc6c35c92a0c70857))

- Update controls
  ([`493e2d8`](https://github.com/fhempy/fhempy/commit/493e2d827ff4ae50900481860615eec7b318a777))

- Update controls
  ([`816dc07`](https://github.com/fhempy/fhempy/commit/816dc0712d22f6fc765f86ce20504930e1f69e6e))

- Update controls
  ([`9597c3a`](https://github.com/fhempy/fhempy/commit/9597c3a57c6b44ac5d86c3fb7c5f647912a6f6b6))

- Update controls
  ([`5b15569`](https://github.com/fhempy/fhempy/commit/5b155690b3eb82e8bdd879bcba7b6756c949c6df))

- Update controls
  ([`9248eb4`](https://github.com/fhempy/fhempy/commit/9248eb4407a10c0264e05941a4e951dfbab752e3))

- Update controls
  ([`69ffec3`](https://github.com/fhempy/fhempy/commit/69ffec33eada0a4831ec3f28409fef92e6ede725))

- Update controls
  ([`c6bf93a`](https://github.com/fhempy/fhempy/commit/c6bf93a875d06df34872faf900b5a46ff1462a72))

- Update controls
  ([`e14160b`](https://github.com/fhempy/fhempy/commit/e14160bb6defd3fe988128dccf936b0acd351010))

- Update controls
  ([`3b2b538`](https://github.com/fhempy/fhempy/commit/3b2b538a44f8e0bc3c5b79a84e76aff6757ee150))

- Update controls
  ([`0d85cfa`](https://github.com/fhempy/fhempy/commit/0d85cfa08d64928c2f637a142960bbf80b3c4244))

- Update controls
  ([`0171c2a`](https://github.com/fhempy/fhempy/commit/0171c2ada8471e86fc18566b0c2849ab8ef9a71b))

- Update controls
  ([`8a5f332`](https://github.com/fhempy/fhempy/commit/8a5f332b18c97dc92f45727b882ac54c21bc55af))

- Update controls
  ([`6976d94`](https://github.com/fhempy/fhempy/commit/6976d94d75a7fd746cd7ca1346b6d644753c919a))

- Update controls
  ([`4a5f0c3`](https://github.com/fhempy/fhempy/commit/4a5f0c3dfa595a2ee431ef430ae39d65295fa9ff))

- Update controls
  ([`d29fb65`](https://github.com/fhempy/fhempy/commit/d29fb65d75ad436b7b702d2d8af438ed1d263ef2))

- Update controls
  ([`e275794`](https://github.com/fhempy/fhempy/commit/e275794bcdc94b6162ff0fbec6a75ef9c50de0b5))

- Update controls
  ([`310695a`](https://github.com/fhempy/fhempy/commit/310695aba0e1f1b8e46f877f334079eb951be2c1))

### Features

- **eq3bt**: Support max_retries attr
  ([`b483878`](https://github.com/fhempy/fhempy/commit/b483878b89e05fe78df9db4df4cbe2498468799c))

- **meross**: Support roller shutter
  ([`eba7e27`](https://github.com/fhempy/fhempy/commit/eba7e2744e80549dd2efd5c733f17222481527b1))

- **nefit**: Support system pressure
  ([`c90669e`](https://github.com/fhempy/fhempy/commit/c90669e3e1a053691eca2356c22fac30bc7a1ce6))

- **pyit600**: Additional attributes added ([#59](https://github.com/fhempy/fhempy/pull/59),
  [`1753761`](https://github.com/fhempy/fhempy/commit/1753761290a41ba11e8959e6010a879554e8b0c9))

- **rct_power**: Add format, add error reading
  ([`0772e76`](https://github.com/fhempy/fhempy/commit/0772e7693cefb66f84bc90b9a633b8cd11f22f56))

- **rct_power**: Attr error_reading, default_...
  ([`584e849`](https://github.com/fhempy/fhempy/commit/584e8495ae323e4f71d2d4db9e4ac4af98bc000a))

- **rct_power**: New attributes
  ([`0651dc5`](https://github.com/fhempy/fhempy/commit/0651dc5dbe48e3ecaf8454a20ad357ecac61be35))

- **rct_power**: Support RCT Power inverter
  ([`76f316f`](https://github.com/fhempy/fhempy/commit/76f316fd280a3209c44e0f6fc91a21bb8f206079))

- **tuya_cloud**: Add tuya open pulsar messaging
  ([`2c49000`](https://github.com/fhempy/fhempy/commit/2c4900090738a80113512877a3a65172246514cb))

- **xiaomi_gateway3**: Support 1371 sensor
  ([`3c04477`](https://github.com/fhempy/fhempy/commit/3c044779f1ccf3d7fafcd7fcdc238425169c90f1))

- **xiaomi_gateway3**: Support BT smoke alarm
  ([`983fe78`](https://github.com/fhempy/fhempy/commit/983fe78877eefa9232091273276a127776bd143b))


## v0.1.207 (2022-01-23)

### Bug Fixes

- **eq3bt**: Fix windowOpenTime/Temp
  ([`47ad1d2`](https://github.com/fhempy/fhempy/commit/47ad1d2c24fb50dba7f1f1ed09041eb4375ac56e))

- **eq3bt**: Windowopentemp starts at 5 degrees
  ([`3ef7e36`](https://github.com/fhempy/fhempy/commit/3ef7e36bdfe2b90cd5f9780ac390decb5d0a3775))

- **esphome**: Fix attr sortby on restart
  ([`a605adf`](https://github.com/fhempy/fhempy/commit/a605adfe0c0704f3e04db94fbb4d59697a4bef3f))

- **esphome**: Fix checkIfDeviceExists
  ([`2b67d7d`](https://github.com/fhempy/fhempy/commit/2b67d7d6dbfc14e1e800dcdd957f5d7a0355bfbd))

- **esphome**: Fix create weblinks
  ([`e4ec22f`](https://github.com/fhempy/fhempy/commit/e4ec22f6597ee96307bc1ea5de6a4d2c22f67264))

- **esphome**: Fix esphome_installer device
  ([`7b0d925`](https://github.com/fhempy/fhempy/commit/7b0d92581d0700e295164e125a909687f97dfd2f))

- **esphome**: Fix weblinks device
  ([`9e93ef0`](https://github.com/fhempy/fhempy/commit/9e93ef00a44e15845906196536651dd858fab87a))

- **fhempy**: Add sentry requirement
  ([`0df8c52`](https://github.com/fhempy/fhempy/commit/0df8c522e369b225878d656a291cf22714e66157))

- **fhempy**: Change sentry sample rate
  ([`3a0d3e5`](https://github.com/fhempy/fhempy/commit/3a0d3e5b4d617cc73f4107801ad4237d4e596672))

- **fhempy**: Clarify peer installation
  ([`9d9a5d3`](https://github.com/fhempy/fhempy/commit/9d9a5d3415afd500948f4043ae02847245998d8f))

- **fhempy**: Fix CoProcess error
  ([`397edde`](https://github.com/fhempy/fhempy/commit/397edde0b39d52b0175454c2fd071b5ce8b2e973))

- **fhempy**: Fix dbus dependency
  ([`09c5717`](https://github.com/fhempy/fhempy/commit/09c5717cee2fd8aa13c911ca5466d1a50dba7f6d))

- **fhempy**: Fix timeout again
  ([`6f920cb`](https://github.com/fhempy/fhempy/commit/6f920cbc79fb1ebfe4394ae147fa908213555d2a))

- **fhempy**: Hopefully fixed a timeout bug
  ([`1c4f6be`](https://github.com/fhempy/fhempy/commit/1c4f6be11f7c8d06b57094bfffafb5ec9fda6ecc))

- **fhempy**: Iodev selection fix
  ([`495e41d`](https://github.com/fhempy/fhempy/commit/495e41da6c4b6054ffa8de5b0cde2ca2e297141c))

- **fhempy**: Link to github releases
  ([`7e3f326`](https://github.com/fhempy/fhempy/commit/7e3f326b3f8cf34728510ada4d2bffc07b6408a4))

- **fhempy**: Remove perf sentry
  ([`cc5d4f8`](https://github.com/fhempy/fhempy/commit/cc5d4f8985ecd3c904f5c9bac78f50170f6da830))

- **fhempy**: Remove sentry as I'm not using it
  ([`0fefcf0`](https://github.com/fhempy/fhempy/commit/0fefcf0dfd67d94f20678cf50dee8f9847233b86))

- **fhempy**: Remove temporary for log
  ([`957a14b`](https://github.com/fhempy/fhempy/commit/957a14b92368af0b8a329bb2fc601eff98518a38))

- **fhempy**: Update zeroconf
  ([`650f7ad`](https://github.com/fhempy/fhempy/commit/650f7ad6176d0d89a54fa638b12da75e50619740))

- **fhempy**: Update zeroconf 0.36.12
  ([`768df9e`](https://github.com/fhempy/fhempy/commit/768df9e8a27d0ac06b1f8e7ccd95ff01a7ec34f5))

- **fhempy**: Use markdown2 instead of markdown
  ([`f2403e6`](https://github.com/fhempy/fhempy/commit/f2403e6457e860afc4b69485e48caf90a0a8c24a))

- **fhempy**: Wait max60s for fhem reply
  ([`1dbcf1e`](https://github.com/fhempy/fhempy/commit/1dbcf1e5e929815864f2791dc6407c3415b30688))

- **googlecast**: Do not stop zeroconf
  ([`720b007`](https://github.com/fhempy/fhempy/commit/720b007c81f3ff41da84485feedd7a0660e5fc5e))

- **googlecast**: Fix endless loop on undefine
  ([`655e3ad`](https://github.com/fhempy/fhempy/commit/655e3adc13a4d7d79036055a2595893f6b98ad60))

- **googlecast**: Fix speak
  ([`5a37d57`](https://github.com/fhempy/fhempy/commit/5a37d57ac0ce598827598918dbe3c50d261f9cf7))

- **googlecast**: Report token errors to user
  ([`a65c64e`](https://github.com/fhempy/fhempy/commit/a65c64ea956e415afa0a2e52dce7e293ba8b5d65))

- **googlecast**: Update lib and change discovery
  ([`13f02e1`](https://github.com/fhempy/fhempy/commit/13f02e1eeba09a4f6f61452727b5a4f3825c64fd))

- **googlecast**: Update lib to 10.1.1
  ([`334d171`](https://github.com/fhempy/fhempy/commit/334d171f3ead33f6b108bd519d0e5d01a2577779))

- **googlecast**: Update lib to 9.4.0
  ([`82a1d6b`](https://github.com/fhempy/fhempy/commit/82a1d6b8431343d4d5ed1a1c9dd8c07de2ac2e28))

- **googlecast**: Update lib/zeroconf
  ([`cab72a7`](https://github.com/fhempy/fhempy/commit/cab72a71694f9754af29d8ccdb64050697717dea))

- **meross**: Fix typo
  ([`08f332e`](https://github.com/fhempy/fhempy/commit/08f332e8c2f08e70429b2f54b40988c37654c01f))

- **mitemp2**: Try to fix mitemp2
  ([`ba558c0`](https://github.com/fhempy/fhempy/commit/ba558c07a56841c998166709447902e6fb671fa7))

- **nefit**: Fix again tomorrow/todayAsSunday
  ([`6449ad2`](https://github.com/fhempy/fhempy/commit/6449ad21485ce005e34d88853b2b71c44192d28e))

- **nefit**: Fix consumption
  ([`11ce422`](https://github.com/fhempy/fhempy/commit/11ce4222a7c9ddbf214eca26a5fdec6b03bea882))

- **nefit**: Fix consumption again
  ([`def458c`](https://github.com/fhempy/fhempy/commit/def458c970e5deae0e60b237a973e3cdcfb93338))

- **nefit**: Fix reconnect, rename readings
  ([`0705e8d`](https://github.com/fhempy/fhempy/commit/0705e8d44ab84743cb99b05ca8252a5a2e0e31e4))

- **nefit**: Fix retrieve dayassunday
  ([`c78e836`](https://github.com/fhempy/fhempy/commit/c78e836598aabf7289213200ce12aad3843e2423))

- **nefit**: Fix some readings
  ([`e4613f9`](https://github.com/fhempy/fhempy/commit/e4613f909156015c190d2d39603f241e4d2769b3))

- **nefit**: Fix today/tomorrowAsSunday
  ([`ff11294`](https://github.com/fhempy/fhempy/commit/ff1129413f761ee9d9badff2d5080ac525c8e469))

- **nefit**: Fix umlaut issue
  ([`76710bf`](https://github.com/fhempy/fhempy/commit/76710bf279eef26303edff96f7cce3de968c5983))

- **nefix**: Readme fixes
  ([`7f698e8`](https://github.com/fhempy/fhempy/commit/7f698e898a7281f3a789ac54284c44261c86fb9f))

- **pyit600**: Minor fixes ([#56](https://github.com/fhempy/fhempy/pull/56),
  [`3bdbaff`](https://github.com/fhempy/fhempy/commit/3bdbaff9f374b4ab7b5fae250b76921b8ea2a98a))

- **pyit600**: Usage description updated ([#58](https://github.com/fhempy/fhempy/pull/58),
  [`9ce8405`](https://github.com/fhempy/fhempy/commit/9ce84058d648878e06cb720d1abdfc505124d388))

- **ring**: Correctly stop update thread
  ([`cec6b74`](https://github.com/fhempy/fhempy/commit/cec6b746886a8991cacb95a10ec361b6f0d7085b))

- **ring**: Ding poll in separate thread
  ([`7fc27a6`](https://github.com/fhempy/fhempy/commit/7fc27a683177ce84b2aaac7eac541c66b6bde574))

- **ring**: Update test
  ([`cef1d64`](https://github.com/fhempy/fhempy/commit/cef1d643813884af75ff54e24296d56fe79aa422))

- **skodaconnect**: Update lib to 1.1.10
  ([`eb19421`](https://github.com/fhempy/fhempy/commit/eb19421b9ddc7c17cddb84847503fa1f5f608fcb))

- **tuya**: Remove error when offline
  ([`91cfa6c`](https://github.com/fhempy/fhempy/commit/91cfa6cf58df2dd789d9675c420849a7c1a04a35))

- **tuya_cloud**: Better error handling
  ([`0d94229`](https://github.com/fhempy/fhempy/commit/0d94229f70039e7b650462101fd3940c8cb26e95))

- **tuya_cloud**: Change lib to 0.4.1
  ([`8ef2e9f`](https://github.com/fhempy/fhempy/commit/8ef2e9f03c64bb0ef69ab6e14aaddd73806251b0))

- **tuya_cloud**: Fix AuthType
  ([`777edc0`](https://github.com/fhempy/fhempy/commit/777edc0327b71e424864f9478e0fbc2564ac51f2))

- **tuya_cloud**: Fix colour_data
  ([`d2fd1ac`](https://github.com/fhempy/fhempy/commit/d2fd1ac0b56540ff589c234489416e95f1973fc4))

- **tuya_cloud**: Fix lib usage
  ([`9b2dccf`](https://github.com/fhempy/fhempy/commit/9b2dccfc4469b0f186d3097b2f4aa1a3898ff058))

- **tuya_cloud**: Fix pow() bug
  ([`275ef99`](https://github.com/fhempy/fhempy/commit/275ef996e953cf65224af85d606d517db07cc8b3))

- **tuya_cloud**: Fix python 3.7
  ([`b28cf4e`](https://github.com/fhempy/fhempy/commit/b28cf4e0213e9ee802c8aec94b40d1840d92ba3f))

- **tuya_cloud**: Fix typo
  ([`e7b8b62`](https://github.com/fhempy/fhempy/commit/e7b8b62c1acf7cc65de83c8cd8688e4c0808fa05))

- **tuya_cloud**: Remove update API calls
  ([`2aac25c`](https://github.com/fhempy/fhempy/commit/2aac25c2426850ee0fa3d419b5eff9e4474b150a))

- **tuya_cloud**: Restart mqtt loop deactivated
  ([`3cbad93`](https://github.com/fhempy/fhempy/commit/3cbad9381002299d3b64f51887838e92dc9fb4fd))

- **tuya_cloud**: Retrieve status every 900s
  ([`c085381`](https://github.com/fhempy/fhempy/commit/c085381fe00d1087feba2afd1a44dea88b0b5e3b))

- **tuya_cloud**: Support python 3.7 again
  ([`b54b5b8`](https://github.com/fhempy/fhempy/commit/b54b5b82683d177691df0a7c0c3bb85ab9670f38))

- **tuya_cloud**: Update lib to 0.6.3 (python>=3.8)
  ([`d2448d7`](https://github.com/fhempy/fhempy/commit/d2448d764ece18b4387420216e86b83f15adb495))

- **tuya_cloud**: Update lib, python>3.7 required!!
  ([`ea69096`](https://github.com/fhempy/fhempy/commit/ea690962be90d0c8713b503008ea52d8d4fe338d))

- **tuya_cloud**: Update tuya iot lib
  ([`3ef9f5b`](https://github.com/fhempy/fhempy/commit/3ef9f5bbddf53aa03d07044b881fedf069733f91))

- **xiaomi_gateway3**: Fix connected state
  ([`08005c0`](https://github.com/fhempy/fhempy/commit/08005c0634846aa21e9b56b977b41d24497bc288))

- **xiaomi_gateway3**: Fix pairing
  ([`26848db`](https://github.com/fhempy/fhempy/commit/26848db865253f70a95851fa44621adc0e783b51))

- **xiaomi_gateway3**: Fix z2m mode
  ([`14f3f5b`](https://github.com/fhempy/fhempy/commit/14f3f5b305e7a76bb61092819c5dc404f66e6206))

- **xiaomi_gateway3**: Fix zigbee2mqtt
  ([`fd10b93`](https://github.com/fhempy/fhempy/commit/fd10b93e9719626add8604b913743a5bcba41694))

- **xiaomi_tokens**: Fix for de server
  ([`63c6c4b`](https://github.com/fhempy/fhempy/commit/63c6c4b458f2432cef97dade4d490f2cc0be7369))

### Chores

- Add pyit600 to readme
  ([`80c28db`](https://github.com/fhempy/fhempy/commit/80c28db765d742ba0e8393bdf2106169918eec6e))

- Fix git
  ([`0b37201`](https://github.com/fhempy/fhempy/commit/0b37201a93357761c4a8f40d588f31f72118b3fc))

- Update controls
  ([`f527d60`](https://github.com/fhempy/fhempy/commit/f527d6019f107645dc0e29883ad8664fb2fcbe2a))

- Update controls
  ([`429b3d8`](https://github.com/fhempy/fhempy/commit/429b3d84bb895e46afe76878938c6cf345c3776a))

- Update controls
  ([`5f28193`](https://github.com/fhempy/fhempy/commit/5f2819320d2cc76c242e043271ee79fbffc4ee7d))

- Update controls
  ([`ba6c953`](https://github.com/fhempy/fhempy/commit/ba6c95394eeb4b9f8b5804223501bc8cf9f076c8))

- Update controls
  ([`83cada6`](https://github.com/fhempy/fhempy/commit/83cada6effb60f1180eaed6d70debba5e52cd73c))

- Update controls
  ([`a75062b`](https://github.com/fhempy/fhempy/commit/a75062bc302f7ed0bec517fdf20320c0fa0e0d46))

- Update controls
  ([`5d92283`](https://github.com/fhempy/fhempy/commit/5d9228324bb764710a4e12c9912ac3eea0d424eb))

- Update controls
  ([`47869ac`](https://github.com/fhempy/fhempy/commit/47869ac31202bc7ab3ce34791b3868027f94598f))

- Update controls
  ([`4184693`](https://github.com/fhempy/fhempy/commit/418469335f3aed21ee3da46fe869b2adf5c0d937))

- Update controls
  ([`7a37281`](https://github.com/fhempy/fhempy/commit/7a37281d77c0a2fd5edabdfe2fc0d81a8e67e740))

- Update controls
  ([`0bc615a`](https://github.com/fhempy/fhempy/commit/0bc615ad8c0ecf7b1fb688f7442ef7bbe0d66035))

- Update controls
  ([`6ec971d`](https://github.com/fhempy/fhempy/commit/6ec971dae7734d12e1e0c6039e50f6644b32fac2))

- Update controls
  ([`d8090e5`](https://github.com/fhempy/fhempy/commit/d8090e537d64044041139ba0aad662d388eb7069))

- Update controls
  ([`c7f17ce`](https://github.com/fhempy/fhempy/commit/c7f17ce64b9e4c240f92cdd044b2515365a7c96f))

- Update controls
  ([`bb837c0`](https://github.com/fhempy/fhempy/commit/bb837c03fc5d407c5a4d50b2dc1d40c2c161c2d0))

- Update controls
  ([`0bc3efa`](https://github.com/fhempy/fhempy/commit/0bc3efa064042e973b8bea2d64aef6cd0163288c))

- Update controls
  ([`bb49b66`](https://github.com/fhempy/fhempy/commit/bb49b663ce3e6230ac5763beab46dd159bb66d0c))

- Update controls
  ([`bf282e5`](https://github.com/fhempy/fhempy/commit/bf282e5cdeffee690284bbc0d3c8bb98b76058ca))

- Update controls
  ([`ac19ade`](https://github.com/fhempy/fhempy/commit/ac19ade79e56e4b29ebd16d3672e374727321617))

- Update controls
  ([`b348a81`](https://github.com/fhempy/fhempy/commit/b348a8147e7362c287270fbe138d696842d8e337))

- Update controls
  ([`1b6f060`](https://github.com/fhempy/fhempy/commit/1b6f060c832f6d380258d4afbf0c607378cafc84))

- Update controls
  ([`c96979b`](https://github.com/fhempy/fhempy/commit/c96979b931abbee09ba3b555a6b0d7f9df2ec80b))

- Update controls
  ([`35278ff`](https://github.com/fhempy/fhempy/commit/35278ff0aac1b5169adaf27af498dcaad391e23c))

- Update controls
  ([`efe8030`](https://github.com/fhempy/fhempy/commit/efe8030c9424ca89c96187d81007cc3162c9224f))

- Update controls
  ([`929d536`](https://github.com/fhempy/fhempy/commit/929d536164930eee659cec387c7dbd2763a37af8))

- Update controls
  ([`832bc6e`](https://github.com/fhempy/fhempy/commit/832bc6ebacca6dc2b5282ca938f9251468467b58))

- Update controls
  ([`0262d7c`](https://github.com/fhempy/fhempy/commit/0262d7cc8a27bbe149cb6a8bdae79c21b94e12a0))

- Update controls
  ([`5fb112d`](https://github.com/fhempy/fhempy/commit/5fb112d732356c546bccd88525c93d76307cd496))

- Update controls
  ([`15e9c53`](https://github.com/fhempy/fhempy/commit/15e9c53e88d778b82ffcd6cfdd77f7996cffc749))

- Update controls
  ([`962df60`](https://github.com/fhempy/fhempy/commit/962df601d9d4a57bf900bbd1015a336b550d1cdc))

- Update controls
  ([`d01a9b8`](https://github.com/fhempy/fhempy/commit/d01a9b8c874a2aab2ddb59321e382e657b66dcdb))

- Update controls
  ([`7ca1a09`](https://github.com/fhempy/fhempy/commit/7ca1a0975bd0c4713f01738b0dac2ec20f247994))

- Update controls
  ([`11cf452`](https://github.com/fhempy/fhempy/commit/11cf45276fbaf06b02c5115e6539a0c8f3b6598c))

- Update controls
  ([`725f580`](https://github.com/fhempy/fhempy/commit/725f580c404375fd02262b97ffb833c085faf8c7))

- Update controls
  ([`1b463bf`](https://github.com/fhempy/fhempy/commit/1b463bf0ef572e8635211476bc5c2cf9bef0633c))

- Update controls
  ([`e28ae40`](https://github.com/fhempy/fhempy/commit/e28ae40aab04f5318d7e1f1d99c16a18160d120b))

- Update controls
  ([`1be3fc0`](https://github.com/fhempy/fhempy/commit/1be3fc0f145ca812585813b7f26c9b81f16c4fc3))

- Update controls
  ([`17fad34`](https://github.com/fhempy/fhempy/commit/17fad34f9398c35a944199c52674f6c0e55d514f))

- Update controls
  ([`3d5f8eb`](https://github.com/fhempy/fhempy/commit/3d5f8ebcda4022895f72d6e5c1e7431e00494c02))

- Update controls
  ([`5de3350`](https://github.com/fhempy/fhempy/commit/5de33500bd4245629f0615df30ce0083dc042f12))

- Update controls
  ([`10ca462`](https://github.com/fhempy/fhempy/commit/10ca462df34df0d271dc080b60801b5b05d634d3))

- Update controls
  ([`2252342`](https://github.com/fhempy/fhempy/commit/22523425d024d920676128432e0d848601efa2c4))

- Update controls
  ([`ca2938d`](https://github.com/fhempy/fhempy/commit/ca2938dafbb73256af8d0230bf399e2a97610ad6))

- Update controls
  ([`e3c76f4`](https://github.com/fhempy/fhempy/commit/e3c76f44b10936d097dc1e2e0fcb02bccd0e8b00))

- Update controls
  ([`a772c14`](https://github.com/fhempy/fhempy/commit/a772c14ea08151ca04c66cdc9814f3cf1d6c164f))

- Update controls
  ([`0e7c318`](https://github.com/fhempy/fhempy/commit/0e7c318eb8c6b178d0eee7c6a308341222abf236))

- Update controls
  ([`ebd668b`](https://github.com/fhempy/fhempy/commit/ebd668bb9f7158148158774653471cd7041db0b3))

- Update controls
  ([`d5835a7`](https://github.com/fhempy/fhempy/commit/d5835a76a3da70035797393864d95a104bc39bfb))

- Update controls
  ([`bb0f4cc`](https://github.com/fhempy/fhempy/commit/bb0f4cc2d29a7a823da3cf621ba537f364211d9d))

- Update controls
  ([`b070894`](https://github.com/fhempy/fhempy/commit/b070894f583c0e6ec7fec05df095fe1088abedec))

- Update controls
  ([`9f86a91`](https://github.com/fhempy/fhempy/commit/9f86a91718935eed54bf7bfac7decc8c39862d89))

- Update controls
  ([`ff44704`](https://github.com/fhempy/fhempy/commit/ff447044d08e731a06292e2dfb7ed0e49b2d82f7))

- Update controls
  ([`9d0964b`](https://github.com/fhempy/fhempy/commit/9d0964b56601c82098fcd629fa0180b73506242d))

- Update controls
  ([`c89bb9c`](https://github.com/fhempy/fhempy/commit/c89bb9c1ccc3c856a1f98f97d2ff1e5195dcf855))

### Features

- **esphome**: Attr port_dashboard
  ([`c52fa7a`](https://github.com/fhempy/fhempy/commit/c52fa7aa7f50bf195803c4b81435832c391c9d7c))

- **fhempy**: Add sentry logging
  ([`4d3cab6`](https://github.com/fhempy/fhempy/commit/4d3cab6a833d21fcb87136550e00b5bd96fffdb6))

- **fhempy**: Support "all" notification in ble
  ([`ea1f5eb`](https://github.com/fhempy/fhempy/commit/ea1f5ebb0d40f5b3efdde39e04d38fd1350a8302))

- **fhempy**: Support iodev select in attr
  ([`3f64c63`](https://github.com/fhempy/fhempy/commit/3f64c633721cee69d9d4042e6a941ae6f97a8895))

- **meross**: Support rgb,bri,ct
  ([`a23f34d`](https://github.com/fhempy/fhempy/commit/a23f34ddb496feba162f51542a6c1f66af26b62b))

- **nefit**: Add outdoor temperature
  ([`ecaadb1`](https://github.com/fhempy/fhempy/commit/ecaadb159dad75b96ea13d1149ca893b588af922))

- **nefit**: Retrieve dayassunday
  ([`8462ba4`](https://github.com/fhempy/fhempy/commit/8462ba421fc30c793b178d4f7b0ea7509f794dbf))

- **nefit**: Support dayassunday set functions
  ([`0ed99f2`](https://github.com/fhempy/fhempy/commit/0ed99f2ddb49d03bf1112efa50684d01c6e2afea))

- **nefit**: Support nefit devices
  ([`ea41aa8`](https://github.com/fhempy/fhempy/commit/ea41aa8d608e19a11c61fafae0c708f9fb7df140))

- **xiaomi_gateway3**: Support non xiaomi zigbee
  ([`be74c22`](https://github.com/fhempy/fhempy/commit/be74c22428b890bf30650f0031eba02bd7507bc9))

- **xiaomi_gateway3**: Support zigbee2mqtt
  ([`3829860`](https://github.com/fhempy/fhempy/commit/3829860d8cdf9ace4b181b3769579874d62eee43))

- **xiaomi_gateway3**: Update to 1.6.0rc2 xgw3 lib
  ([`bcf7f8d`](https://github.com/fhempy/fhempy/commit/bcf7f8d9d303efadafc5f33c0166b5d38fa575c0))


## v0.1.153 (2021-10-23)

### Bug Fixes

- **eq3bt**: Fix circular import
  ([`0ffe738`](https://github.com/fhempy/fhempy/commit/0ffe7383c645ceecfa7d4411437a8f009245e9a9))

- **esphome**: Fix path again
  ([`d35b0af`](https://github.com/fhempy/fhempy/commit/d35b0af64b8a2603385f9bc499c40fd549d18c89))

- **esphome**: Fix weblink creation
  ([`60ebbcf`](https://github.com/fhempy/fhempy/commit/60ebbcf2896802410dd5b1f8c2b6d96cef2bddae))

- **esphome**: Fix weblink creation (2)
  ([`3df3ec0`](https://github.com/fhempy/fhempy/commit/3df3ec013400939ce17a6ba1883ef8eff256a964))

- **esphome**: Revert path change
  ([`7452ebb`](https://github.com/fhempy/fhempy/commit/7452ebb20fa012bda4a6a52bc955e20cf7dd24b1))

- **esphome**: Set path for esphome
  ([`5b80c65`](https://github.com/fhempy/fhempy/commit/5b80c65b4ffcb3acbeca3dff2725f980b2cfa34d))

- **esphome**: Update library
  ([`56af685`](https://github.com/fhempy/fhempy/commit/56af685dba0cf25c362a3dd320acc8ae795695e4))

- **fhempy**: Better logging
  ([`d35fff7`](https://github.com/fhempy/fhempy/commit/d35fff7c6bf35197ddb0e0323d10e9029dd0fab7))

- **fhempy**: Better logging
  ([`38337ea`](https://github.com/fhempy/fhempy/commit/38337ea15575c56cc3cb3d4edad2e6050e1413f3))

- **fhempy**: Do not use legacy websockets
  ([`c5ea3c1`](https://github.com/fhempy/fhempy/commit/c5ea3c1e1969058a03f71314598491477c5f4b79))

- **fhempy**: Fix circular imports
  ([`6feb2e9`](https://github.com/fhempy/fhempy/commit/6feb2e9641f0122402f6840030fc1b0a41d7b1ef))

- **fhempy**: Fix fhem help
  ([`220bf15`](https://github.com/fhempy/fhempy/commit/220bf1544dee7103dc40b5afdc6bd0f93d945ee0))

- **fhempy**: Fix fhempyServer module
  ([`c969a27`](https://github.com/fhempy/fhempy/commit/c969a279c2ee1ba0b60afac96091695d72d9a243))

- **fhempy**: Make installation easier on debian 11
  ([`6857d47`](https://github.com/fhempy/fhempy/commit/6857d475dd67cba27fdf074949e87741fadcc4e2))

- **fhempy**: Reducing >100ms "blocking"
  ([`a4d2799`](https://github.com/fhempy/fhempy/commit/a4d27996c83ae197145b5ebd1dbcace3f90b2471))

- **fhempy**: Revert websockets change
  ([`4c4bf7e`](https://github.com/fhempy/fhempy/commit/4c4bf7e27f286cf1f794a0b4c41f142b7de95612))

- **googlecast**: Fix circular import
  ([`6d705de`](https://github.com/fhempy/fhempy/commit/6d705def909adef171a8d461d10ea5cbf9a44a8a))

- **meross**: Fix garage readings
  ([`b65e004`](https://github.com/fhempy/fhempy/commit/b65e004ad9942063cc6d24eefcec6e4292a1e7ea))

- **meross**: Fix open/close
  ([`63e25bd`](https://github.com/fhempy/fhempy/commit/63e25bdda3adcb54ee75109601a52e0fee3219b4))

- **tuya_cloud**: Change info to debug
  ([`55b5ed5`](https://github.com/fhempy/fhempy/commit/55b5ed5aea41c94fc97ab5ac6edd6692c98415bf))

- **xiaomi_gateway3**: Fix circular import
  ([`d9402b9`](https://github.com/fhempy/fhempy/commit/d9402b9e4d3554ac15532351e15b684f081f42ca))

- **xiaomi_gateway3**: Update readme
  ([`541d941`](https://github.com/fhempy/fhempy/commit/541d941f5f0a08b9c5e5f04e2bd3dba4e41e3a6f))

### Chores

- Add markdown
  ([`58a0e45`](https://github.com/fhempy/fhempy/commit/58a0e455e4d5baa754a66ff20f8eb7f1ca11739c))

- Update controls
  ([`7b8532e`](https://github.com/fhempy/fhempy/commit/7b8532e4926c960dc96203a6dba6b6a38a377032))

- Update controls
  ([`cd92aa5`](https://github.com/fhempy/fhempy/commit/cd92aa54dd0255fc70003e4b494c262712d87f33))

- Update controls
  ([`5465581`](https://github.com/fhempy/fhempy/commit/5465581ff9bef8af7f751e08c6e0107450601085))

- Update controls
  ([`10df7d2`](https://github.com/fhempy/fhempy/commit/10df7d2a67e4726640c272b012757652cfc7825d))

- Update controls
  ([`772c654`](https://github.com/fhempy/fhempy/commit/772c654a5c24a97f5f272f1f7509c5d9426aba38))

- Update controls
  ([`7636dc2`](https://github.com/fhempy/fhempy/commit/7636dc2b30b759867958aa7ee20b46ac9d71d7f7))

- Update controls
  ([`9a95963`](https://github.com/fhempy/fhempy/commit/9a9596356caac7fbb5a614b4c9c6d173326f5725))

- Update controls
  ([`4d8be12`](https://github.com/fhempy/fhempy/commit/4d8be12a366332383a06bb09c599d7c3d10d58df))

- Update controls
  ([`7647557`](https://github.com/fhempy/fhempy/commit/764755777c26bc5161bd535ca8c236acfe88f84d))

- Update controls
  ([`249c4c0`](https://github.com/fhempy/fhempy/commit/249c4c0e3b005f5800f0accd62a7b2dca0df0525))

- Update controls
  ([`eb6d5aa`](https://github.com/fhempy/fhempy/commit/eb6d5aa61185320dce534e9cfc51d111daf8085d))

- Update controls
  ([`9b6a2df`](https://github.com/fhempy/fhempy/commit/9b6a2dfe95e5fb052bcae95debebaa410d0a722f))

- Update controls
  ([`e42e8e3`](https://github.com/fhempy/fhempy/commit/e42e8e38c44cfdbe69fdc8e15fd635783291b438))

- Update controls
  ([`fe7303d`](https://github.com/fhempy/fhempy/commit/fe7303df768fa542c04470a551fa26d4d5ca2650))

- Update controls
  ([`841f3ce`](https://github.com/fhempy/fhempy/commit/841f3ce04a7fda8444b4869dfd48b5534256a741))

- Update controls
  ([`493f86d`](https://github.com/fhempy/fhempy/commit/493f86dc2788a4a94317e4bb9387a381656d94d4))

### Features

- **erelax_vaillant**: Add duration for temp
  ([`d96f897`](https://github.com/fhempy/fhempy/commit/d96f897a18b29bb03af3838869b710aa996968ae))

- **esphome**: Add install link
  ([`6a22557`](https://github.com/fhempy/fhempy/commit/6a225570b39d201f670061cbe96b288ad0fdd99b))

- **fhempy**: Use readme as help in fhem
  ([`faf245f`](https://github.com/fhempy/fhempy/commit/faf245f403af6da5d752a2ebce248bb2d3d0c212))

- **meross**: Support garage opener
  ([`dd4136e`](https://github.com/fhempy/fhempy/commit/dd4136e3ded61788242771ddd70fe37cfaff2e8e))


## v0.1.137 (2021-10-12)

### Bug Fixes

- **BindingsIo**: Fix possible 100% cpu bug
  ([`947a90e`](https://github.com/fhempy/fhempy/commit/947a90e472034186656128676ba7d16f728950b3))

- **discover_mdns**: Use async zeroconf
  ([`6ad6445`](https://github.com/fhempy/fhempy/commit/6ad6445e202e5cbe0a486b2701a775b6b32d599d))

- **dlna_dmr**: Fix get_local_ip
  ([`e12f602`](https://github.com/fhempy/fhempy/commit/e12f60233cb5bd703d091a47bc21a3261d926331))

- **erelax_vaillant**: Fix away/manual readings
  ([`ab0cc0c`](https://github.com/fhempy/fhempy/commit/ab0cc0ca69a24b66dbef4ff7343f11297588425f))

- **erelax_vaillant**: Fix away/manual readings
  ([`31dfb46`](https://github.com/fhempy/fhempy/commit/31dfb464fc2a79121cbe0ea89a2e890954244f5c))

- **erelax_vaillant**: Fix readings again
  ([`4fcb9d2`](https://github.com/fhempy/fhempy/commit/4fcb9d24c6deadbc1b622dc7dd9df4d26a6be645))

- **erelax_vaillant**: Set endtime 0 if not active
  ([`9103634`](https://github.com/fhempy/fhempy/commit/91036349b24ded901051833a79aecf920af23f0f))

- **esphome**: Fix deprecation warning
  ([`49af229`](https://github.com/fhempy/fhempy/commit/49af2290a0527370857292c23bc51b9a9a522b2f))

- **esphome**: Fix restart
  ([`be47a72`](https://github.com/fhempy/fhempy/commit/be47a7221fc1814c091992393652c4c767a8b203))

- **fhempy**: Add 3.8,3.9 tests
  ([`d06989d`](https://github.com/fhempy/fhempy/commit/d06989d3bd9aa713cb8eea87c163aa9471be0ae0))

- **fhempy**: Add debug output
  ([`3b09a35`](https://github.com/fhempy/fhempy/commit/3b09a351db8851dfc5b34b684768d093e1a8ba45))

- **fhempy**: Add exception handling
  ([`bcaaf97`](https://github.com/fhempy/fhempy/commit/bcaaf970f4b0f2e239bba52fe7c136f92c95218c))

- **fhempy**: Add use Color
  ([`89c8264`](https://github.com/fhempy/fhempy/commit/89c8264adab1a2d788d73c0e1caaa438aa7af850))

- **fhempy**: Better error handling
  ([`5910b6a`](https://github.com/fhempy/fhempy/commit/5910b6ae1fe3a6ea2e2cb97cdcf45ba782a25024))

- **fhempy**: Better error handling
  ([`e4f2ba2`](https://github.com/fhempy/fhempy/commit/e4f2ba2a2d1c46b9bc767119ff4f4519e61ce724))

- **fhempy**: Change log name to fhempy
  ([`ce8fac5`](https://github.com/fhempy/fhempy/commit/ce8fac5e3faa8fa8db360d787dc481288ba045f0))

- **fhempy**: Change logfile name to fhempy
  ([`2dc88df`](https://github.com/fhempy/fhempy/commit/2dc88df1177c69990926d5e55852656ee365f666))

- **fhempy**: Fix cryptography installation
  ([`a7b4b6e`](https://github.com/fhempy/fhempy/commit/a7b4b6e5a5357f6b409656f4f79d99ce1b6154a3))

- **fhempy**: Fix github sec alert
  ([`6be1403`](https://github.com/fhempy/fhempy/commit/6be14039106babb653faa048336827e1719533bb))

- **fhempy**: Fix log
  ([`d3d11c4`](https://github.com/fhempy/fhempy/commit/d3d11c440c107fa21a871e331c7834add1e820ad))

- **fhempy**: Fix no response
  ([`a2656a0`](https://github.com/fhempy/fhempy/commit/a2656a0e0c00260e299e0593751fd22f503d67bc))

- **fhempy**: Fix NO RESPONSE msgs
  ([`3413202`](https://github.com/fhempy/fhempy/commit/341320259b85f2d545c62cf898c060025181db5a))

- **fhempy**: Fix possible crash on reconnect
  ([`d68d60b`](https://github.com/fhempy/fhempy/commit/d68d60bcf9f52c145ad6be221fb6a7fe7388ee03))

- **fhempy**: Fix pythontype handling
  ([`8c43843`](https://github.com/fhempy/fhempy/commit/8c4384324501b03fdbeb712bacf0ca1fa773800f))

- **fhempy**: Fix release script
  ([`de82f89`](https://github.com/fhempy/fhempy/commit/de82f891c300feda26bc35168119293a520991f6))

- **fhempy**: Fix room for fhempy log
  ([`9662148`](https://github.com/fhempy/fhempy/commit/966214849c577e085dd3e796bb4ba71a7367a721))

- **fhempy**: Fix shutdown after update
  ([`3d7d556`](https://github.com/fhempy/fhempy/commit/3d7d5569ee5416e08ed793791a55b5d3e15531d8))

- **fhempy**: Fix tests
  ([`8cd8c71`](https://github.com/fhempy/fhempy/commit/8cd8c7116eab1c0e53f55413c4e82bacb7eaa324))

- **fhempy**: Fix tests
  ([`b1e68a8`](https://github.com/fhempy/fhempy/commit/b1e68a88ff25565a63c89b45a9a550fd45434d26))

- **fhempy**: Fix tests for 3.7
  ([`c620d09`](https://github.com/fhempy/fhempy/commit/c620d0992acd3e94b309b9bda493e92775abf30f))

- **fhempy**: Fix update
  ([`6f381c1`](https://github.com/fhempy/fhempy/commit/6f381c1be050f3ee26d4cbd236b2e2da447c581f))

- **fhempy**: Fix version
  ([`ed0159d`](https://github.com/fhempy/fhempy/commit/ed0159da60a40da8077cee4cf77855965084062a))

- **fhempy**: Fix zeroconf
  ([`bf048e3`](https://github.com/fhempy/fhempy/commit/bf048e322a58949eef11f305ecf09435b24ebda9))

- **fhempy**: Fix zeroconf exception
  ([`7ad2e73`](https://github.com/fhempy/fhempy/commit/7ad2e73c4140fa99ccac5a9a28fcc094fa890a61))

- **fhempy**: Flake8 fixes
  ([`519658c`](https://github.com/fhempy/fhempy/commit/519658ccbad6ebc9c8eb27f4dc9025913f7fdb4f))

- **fhempy**: Handle zeroconf exceptions
  ([`eebf78f`](https://github.com/fhempy/fhempy/commit/eebf78f761909ded5228cb0e32e99a89bd7cbeab))

- **fhempy**: Log successfull update
  ([`2a3e37f`](https://github.com/fhempy/fhempy/commit/2a3e37f75db9b7277344e8fe0e255f31f1a59f9f))

- **fhempy**: Raise error if pkg install fails
  ([`8b15dcd`](https://github.com/fhempy/fhempy/commit/8b15dcd19180451b45f3de4aa420938334f951d2))

- **fhempy**: Rename to fhempy
  ([`3ee719c`](https://github.com/fhempy/fhempy/commit/3ee719c336ba7ddb834ecd236e4e66961c6cb7d7))

- **fhempy**: Rename to fhempy
  ([`74442ea`](https://github.com/fhempy/fhempy/commit/74442ea9c4c03e748e4734df95ae6c4c93ef72ce))

- **fhempy**: Rename to fhempy
  ([`53c68c0`](https://github.com/fhempy/fhempy/commit/53c68c0f95b584ade1d6283a8208295f8e5038be))

- **fhempy**: Rename to fhempy
  ([`7aac6cb`](https://github.com/fhempy/fhempy/commit/7aac6cb07e8195835c5b28b5227caeaa8b7fa81d))

- **fhempy**: Rename to fhempy
  ([`058ba5f`](https://github.com/fhempy/fhempy/commit/058ba5f385c90a6ae79a27f575fcd90390af4448))

- **fhempy**: Rename to fhempy
  ([`11e8f99`](https://github.com/fhempy/fhempy/commit/11e8f99f033481a4bd44e58007831d9036d823f2))

- **fhempy**: Rename to fhempy
  ([`38121ce`](https://github.com/fhempy/fhempy/commit/38121ce24260cf4dfd8291901c760008d6ee48e8))

- **fhempy**: Update aiohttp library
  ([`f00540a`](https://github.com/fhempy/fhempy/commit/f00540abbc6daf6c8b8ba81772c3bef6769499fd))

- **fhempy**: Update cryptography
  ([`b154eb6`](https://github.com/fhempy/fhempy/commit/b154eb6b592cb672dbaabefc45b37e11ef304bce))

- **fhempy**: Update requirements
  ([`3dd10df`](https://github.com/fhempy/fhempy/commit/3dd10dfa1e86c88c3b68aa1b8a3d89f15aaf553b))

- **fhempy**: Update requirements
  ([`f327a5a`](https://github.com/fhempy/fhempy/commit/f327a5a5e5abd3393c336743a376618d5136176a))

- **fhempy**: Update requirements
  ([`02de53d`](https://github.com/fhempy/fhempy/commit/02de53de90b910c9a00a16267961869e5848ee41))

- **fhempy**: Update zeroconf lib
  ([`40eefeb`](https://github.com/fhempy/fhempy/commit/40eefebec873f5ebba506bbd0aa9bb47f73db44c))

- **googlecast**: Fix spotify play
  ([`08ea929`](https://github.com/fhempy/fhempy/commit/08ea929003d6966c587aed433f6fefbe70e13cdf))

- **googlecast**: Fix spotify, add speak_lang attr
  ([`6a81f15`](https://github.com/fhempy/fhempy/commit/6a81f15dbce5d2b57489b1c0cffec88fe5653c53))

- **googlecast**: Remove spotify_token dependency
  ([`ab8f872`](https://github.com/fhempy/fhempy/commit/ab8f8726158eb7037a62e98517a61b2760fbc47f))

- **meross**: Add usage
  ([`ccd7a4c`](https://github.com/fhempy/fhempy/commit/ccd7a4cd9b84573fbc472a024c0e1854fb509038))

- **miflora**: Fix deadlocks
  ([`21810f8`](https://github.com/fhempy/fhempy/commit/21810f8f6680186b329db31e5a6de8fc0010b0aa))

- **miio**: Update miio lib
  ([`32cbc78`](https://github.com/fhempy/fhempy/commit/32cbc78d21326edc760425c32727ddea5f7a380b))

- **mitemp**: Latest mitemp lib not working
  ([`9e2dcfc`](https://github.com/fhempy/fhempy/commit/9e2dcfc092d9102248bc8b4ef28c340505d5fc46))

- **mitemp**: Update library
  ([`6919917`](https://github.com/fhempy/fhempy/commit/691991759cbc9909ede6aa44b23c030d9350d234))

- **object_detection**: Fix image detection
  ([`cc5c8de`](https://github.com/fhempy/fhempy/commit/cc5c8defa3457d5a60d812c062623654ed3b0e9e))

- **object_detection**: Update lib
  ([`8273a31`](https://github.com/fhempy/fhempy/commit/8273a314ed001c7b54ff324f3831be389bc09e1d))

- **ring**: Fix battery/volume updates
  ([`936cc49`](https://github.com/fhempy/fhempy/commit/936cc495c86040d13fc34e11668daf6d32967aa1))

- **ring**: Fix ring auth
  ([`ebc454d`](https://github.com/fhempy/fhempy/commit/ebc454d5302b3f9356b9d54efab6d76f833c5d35))

- **ring**: Fix update_health_data
  ([`747a129`](https://github.com/fhempy/fhempy/commit/747a12996a9b2552256fe0492086150c94586e5d))

- **ring**: Revert ring_doorbell lib to 0.6.2
  ([`71b9511`](https://github.com/fhempy/fhempy/commit/71b9511e47751eb93e2365f0861918aabfe738cd))

- **skodaconnect**: Climatisation fix
  ([`8f2bc7d`](https://github.com/fhempy/fhempy/commit/8f2bc7da3d0767897d31269a5fba91e2c3854f0c))

- **skodaconnect**: Fix climater with new library
  ([`bdc8058`](https://github.com/fhempy/fhempy/commit/bdc8058c2d759454e6919b16d04aa36238de1d2e))

- **skodaconnect**: Fix climatisation
  ([`1870427`](https://github.com/fhempy/fhempy/commit/18704278f393203e487899b79ca6fe2b7b065745))

- **skodaconnect**: Fix climatisation
  ([`527214f`](https://github.com/fhempy/fhempy/commit/527214fa5be15a7ba52b726472f1900b43262f61))

- **skodaconnect**: Fix typo auxiliary
  ([`9455fc2`](https://github.com/fhempy/fhempy/commit/9455fc2b8fd66c329f4eb3e30b67e9fabd31cee6))

- **skodaconnect**: Fix update readings ([#21](https://github.com/fhempy/fhempy/pull/21),
  [`cd0aef9`](https://github.com/fhempy/fhempy/commit/cd0aef9dec0350570b9b6667e356db53216e631e))

Fix Error: Traceback (most recent call last): File
  "/opt/fhem/.local/lib/python3.7/site-packages/fhempy/lib/skodaconnect/skodaconnect.py", line 243,
  in update_readings_once if self._update_readings == "always": AttributeError: 'skodaconnect'
  object has no attribute '_update_readings'

- **skodaconnect**: Fix update_interval/_readings
  ([`8ee0686`](https://github.com/fhempy/fhempy/commit/8ee0686595e22337b0f5bf8c17720ec09a3a33a8))

- **skodaconnect**: Update lib to 1.1.2
  ([`a012022`](https://github.com/fhempy/fhempy/commit/a012022ae7ccb7c746df448d0b99975251fa25ce))

- **skodaconnect**: Update lib to 1.1.3
  ([`ae47357`](https://github.com/fhempy/fhempy/commit/ae4735782c9d15a7a408de965b27bcdb422c1d23))

- **skodaconnect**: Update lib to 1.1.4
  ([`192c4f3`](https://github.com/fhempy/fhempy/commit/192c4f3ac70b1b2ee33298f8d23d3aba7b025e79))

update to latest lib with fix honkandflash and turn pheater off

- **skodaconnect**: Update library
  ([`dc2035b`](https://github.com/fhempy/fhempy/commit/dc2035bb80810343eae441279ce52d1d1eddbbea))

- **skodaconnect**: Update library to 1.0.52
  ([`f14583e`](https://github.com/fhempy/fhempy/commit/f14583ef3b6beb5032064aeb016fe0966238cbe8))

- **spotify**: Change auth url
  ([`63319ba`](https://github.com/fhempy/fhempy/commit/63319bad78301caae4b0273745e459969fcf308f))

- **spotify**: Fix deprecation warning
  ([`a852b75`](https://github.com/fhempy/fhempy/commit/a852b75cd13a06ae90ad8b004225fb04014b0b45))

- **spotify_connect_player**: Fix deprecation warn
  ([`e9bc04b`](https://github.com/fhempy/fhempy/commit/e9bc04bc61cf439b12e6ad4b5101ca57f1bab2e6))

- **tests**: Fix ring test
  ([`9098245`](https://github.com/fhempy/fhempy/commit/90982456484aec502ceeefe08c3a4be9e0ff9db4))

- **tests**: Fix update test
  ([`b170df1`](https://github.com/fhempy/fhempy/commit/b170df1cfb06185c83aad5aa8a8c05aa183d89c9))

- **tuya**: Create unknown devices
  ([`3a57f5b`](https://github.com/fhempy/fhempy/commit/3a57f5bb5bbd3697ad19e8d58a0cff5da9267ad2))

- **tuya**: Fix attributes
  ([`1bd998e`](https://github.com/fhempy/fhempy/commit/1bd998e478ff6e278b889169baeb89d0493031cb))

- **tuya_cloud**: Better error handling
  ([`056ab5c`](https://github.com/fhempy/fhempy/commit/056ab5c4c5583f490c17b7d007b347f1d08ca2a4))

- **tuya_cloud**: Fix again colour_data
  ([`82998c7`](https://github.com/fhempy/fhempy/commit/82998c757357c9c9aee4fbc0b7c83ac8d9170cfb))

- **tuya_cloud**: Fix autocreation of new devices
  ([`80607f2`](https://github.com/fhempy/fhempy/commit/80607f2c566e6cf548e3eee786cc00df516e50ec))

- **tuya_cloud**: Fix colour_data
  ([`c87c985`](https://github.com/fhempy/fhempy/commit/c87c9857c67b164cca75f87f5ff2b28fc284b5ac))

- **tuya_cloud**: Fix colour_data
  ([`b46189c`](https://github.com/fhempy/fhempy/commit/b46189c60d0f0e58797b2dd0e8024ddfd97a66f8))

- **tuya_cloud**: Fix colour_data again
  ([`fd37524`](https://github.com/fhempy/fhempy/commit/fd37524f94bc30667b75849b1933e223d92df361))

- **tuya_cloud**: Fix default code for state
  ([`deedac5`](https://github.com/fhempy/fhempy/commit/deedac5f4853c92d3d79b6848b89542134dfdaf0))

- **tuya_cloud**: Fix devnames with dashes
  ([`54e2f7c`](https://github.com/fhempy/fhempy/commit/54e2f7cb1de5f8bc844eb18f4332fbbbb8c7151d))

- **tuya_cloud**: Fix reading updates
  ([`572c088`](https://github.com/fhempy/fhempy/commit/572c0880747a8535f9092f87cc12ee91e0910f6c))

- **tuya_cloud**: Fix reading updates
  ([`54a1259`](https://github.com/fhempy/fhempy/commit/54a12595ec52bb6bb13a6619a77e26d16b161654))

- **tuya_cloud**: Fix readings for unsupported devs
  ([`8dea541`](https://github.com/fhempy/fhempy/commit/8dea541efce093b80eb187a051d00fc1051f55a0))

- **tuya_cloud**: Fix reset_reading
  ([`48410ec`](https://github.com/fhempy/fhempy/commit/48410ecfbe89b1c0310e83c4676c9407900551ad))

- **tuya_cloud**: Fix rgb readings
  ([`5257ff2`](https://github.com/fhempy/fhempy/commit/5257ff2428219e75767b4f756734d7dbf1982bbf))

- **tuya_cloud**: Fix set_json
  ([`246584f`](https://github.com/fhempy/fhempy/commit/246584fc1fd7adc6d4743e6dc9be9c43c8a28498))

- **tuya_cloud**: Fix startup issues
  ([`a9c2e99`](https://github.com/fhempy/fhempy/commit/a9c2e99db2fd0730b95bb3a1dab5e8f853753ec1))

- **tuya_cloud**: Fix switch
  ([`d1d1e03`](https://github.com/fhempy/fhempy/commit/d1d1e03f629985175a0bae88f797f5cc49ab1b0d))

- **tuya_cloud**: Fix tuya lib version
  ([`9cb101e`](https://github.com/fhempy/fhempy/commit/9cb101e9ba9812e5060039eebb105e4f95855385))

- **tuya_cloud**: Handle exception on mqtt stop
  ([`de40876`](https://github.com/fhempy/fhempy/commit/de4087678f95429e9c86bf4ee3cd767f6836a326))

- **tuya_cloud**: Handle stop() exceptions
  ([`8bb081a`](https://github.com/fhempy/fhempy/commit/8bb081aa46f55a98a3900fc062b77fdd8369c16f))

- **tuya_cloud**: Handle unsupported devices
  ([`0c224bd`](https://github.com/fhempy/fhempy/commit/0c224bd5d05825c6da004890574640442df6566c))

- **tuya_cloud**: One more fix
  ([`4a8dc19`](https://github.com/fhempy/fhempy/commit/4a8dc199c0fbb5ea99105e7ee47e0c83a0acbc96))

- **tuya_cloud**: Some fixes
  ([`357ddf1`](https://github.com/fhempy/fhempy/commit/357ddf1299a123e28c3b18571b64ced5da2aeac4))

- **tuya_cloud**: Support devices with umlauts
  ([`df937dc`](https://github.com/fhempy/fhempy/commit/df937dc0c9298ac0dea0a795510ea14330b0b2d9))

- **tuya_cloud**: Update tuya lib
  ([`8059a68`](https://github.com/fhempy/fhempy/commit/8059a68023c693e0035bd163cdb6a393a53a63d4))

- **xiaomi_gateway3**: Fix attr usage
  ([`eb1f4b1`](https://github.com/fhempy/fhempy/commit/eb1f4b180944d28697fd49a0c4b7be5730d9e326))

- **xiaomi_gateway3**: Fix gateway device
  ([`24f0b13`](https://github.com/fhempy/fhempy/commit/24f0b13aa29f557ec3ccee32e78c18fc03a619ef))

- **xiaomi_gateway3**: Fix motion sensor reset
  ([`37222fc`](https://github.com/fhempy/fhempy/commit/37222fcd1d52c09cb97ba5943d939436c40d56a8))

- **xiaomi_gateway3**: Fix reading updates
  ([`d8a7ff0`](https://github.com/fhempy/fhempy/commit/d8a7ff04545b8411c0692df3f5d42cf44f14bec8))

- **xiaomi_gateway3**: Fix temp symbol
  ([`b033d42`](https://github.com/fhempy/fhempy/commit/b033d421c0634375fda99512b91e99b5dcb9e27c))

- **xiaomi_gateway3**: Remove added_device reading
  ([`700e361`](https://github.com/fhempy/fhempy/commit/700e361417c9fc4ea634874b2f447396657c85fc))

- **xiaomi_gateway3**: Small fixes
  ([`d96bbc8`](https://github.com/fhempy/fhempy/commit/d96bbc849c24fb275e8bc3e3f3b0095f81464ccc))

- **xiaomi_gateway3**: Sort imports
  ([`89c14bc`](https://github.com/fhempy/fhempy/commit/89c14bc1477a91be51c86a80666f12e94430cb04))

- **xiaomi_tokens**: Fix create miio device
  ([`f8e4352`](https://github.com/fhempy/fhempy/commit/f8e43525f62f00939f60d0ee30349246203682db))

- **xiaomi_tokens**: Fix device creation
  ([`ebbc3bb`](https://github.com/fhempy/fhempy/commit/ebbc3bb61f20fba4ff8d1eadd1af61017abe956e))

- **xiaomi_tokens**: Make readings country specific
  ([`efe1b7a`](https://github.com/fhempy/fhempy/commit/efe1b7a4f37d3530b2f92a906e45f202d67e6d21))

### Chores

- Add git to apt installation
  ([`7139cea`](https://github.com/fhempy/fhempy/commit/7139cea69debcfe74bb06b1b8879169ac363e51b))

- Add relax_vaillant
  ([`5c649c9`](https://github.com/fhempy/fhempy/commit/5c649c9fae3a8bf7ab1466976e9a716079712491))

- Add skodaconnect
  ([`65077a3`](https://github.com/fhempy/fhempy/commit/65077a30a4ab466ad2ae2ff0318bcdccd693dbc2))

- Add tox-gh-actions
  ([`d0072a3`](https://github.com/fhempy/fhempy/commit/d0072a3fbb6415ffc8f3d5da2ca8ee4641dfe562))

- Add tuya_cloud
  ([`b79ce33`](https://github.com/fhempy/fhempy/commit/b79ce33e81877e4a7d4ca80d0d612b15b5af9b76))

- Add tuya_cloud recommandation
  ([`cc8dfb8`](https://github.com/fhempy/fhempy/commit/cc8dfb85a08e052d240ba20cfe8424af42dca529))

- Add update test
  ([`6870fc7`](https://github.com/fhempy/fhempy/commit/6870fc78f2424d24cc8f37c97666745793b80eb9))

- Add warema
  ([`9ed5a7b`](https://github.com/fhempy/fhempy/commit/9ed5a7b9d049eb9aadd6c75e9d804c37b58760de))

- Add xiaomi_gateway3 tests
  ([`46e9e62`](https://github.com/fhempy/fhempy/commit/46e9e62172ab6405130400c617536a9a43d20458))

- Change to tuya cloud
  ([`4416307`](https://github.com/fhempy/fhempy/commit/4416307d60801b46fa8f6f938d85de242fab65db))

- Fix gh actions
  ([`1da180e`](https://github.com/fhempy/fhempy/commit/1da180eeca798da27f8f4369315a54daab61abfc))

- Fix namings
  ([`e6f986b`](https://github.com/fhempy/fhempy/commit/e6f986b38e5f2471b95a2eaeb4ead6646342ea45))

- Fix readme for pypi
  ([`34c8587`](https://github.com/fhempy/fhempy/commit/34c8587fc278b29cdcbd6c042c9d605755a6eedf))

- Fix requirements for dev
  ([`60a6bea`](https://github.com/fhempy/fhempy/commit/60a6beabcdb125e7872dcd1bcad735de9a0756bd))

- Fix staticmethod annotation
  ([`02b11ab`](https://github.com/fhempy/fhempy/commit/02b11abc0fe63d22169e48b9fc3ccb39dd3d9804))

- Gh actions tests
  ([`9d80155`](https://github.com/fhempy/fhempy/commit/9d801556a90a5ea609b0de80907f64a89dbbdd35))

- Install apt deps
  ([`ba7cb89`](https://github.com/fhempy/fhempy/commit/ba7cb89b748647e4e741fd936186716f520f7d61))

- Minor code style changes
  ([`2204f05`](https://github.com/fhempy/fhempy/commit/2204f0575ea3e8f097b2ee70762b9cc5161a794e))

- Remove return
  ([`f62078e`](https://github.com/fhempy/fhempy/commit/f62078e3091b1bfe4401d950c92a9a232ebb9b7c))

- Rename
  ([`81af60c`](https://github.com/fhempy/fhempy/commit/81af60cdefec262cccb1e7d50d7409b600f4155e))

- Run tests only for python 3.7
  ([`a73d685`](https://github.com/fhempy/fhempy/commit/a73d685ccc296d355877bf0abbf04ce5473fa5c0))

- Update controls
  ([`c041fb9`](https://github.com/fhempy/fhempy/commit/c041fb9df4ba93aa36f49c3cfda01ab3053d8372))

- Update controls
  ([`5ddb39d`](https://github.com/fhempy/fhempy/commit/5ddb39d89832deb1ef0048074f9bb07a973adcb6))

- Update controls
  ([`af1f4ee`](https://github.com/fhempy/fhempy/commit/af1f4ee466e069b9db2b1bdb9cb630018792a7f2))

- Update controls
  ([`ee0068a`](https://github.com/fhempy/fhempy/commit/ee0068ad00bc176470559b00aec80540310b2078))

- Update controls
  ([`27c2b9e`](https://github.com/fhempy/fhempy/commit/27c2b9e26b96cb2cd02810cbb02b908cca42c75d))

- Update controls
  ([`55c98f7`](https://github.com/fhempy/fhempy/commit/55c98f7409fef5f8961d67d7812415a6b15618cb))

- Update controls
  ([`8a57e41`](https://github.com/fhempy/fhempy/commit/8a57e4165d2dd0700054121b4eb37c93f655ffa3))

- Update controls
  ([`1cac9ea`](https://github.com/fhempy/fhempy/commit/1cac9ea509bacb31a9cfb6a600edd11c3d6d4adc))

- Update controls
  ([`b633b62`](https://github.com/fhempy/fhempy/commit/b633b622c527cef70e6078ecfc2325fa4ea5d189))

- Update controls
  ([`006eaac`](https://github.com/fhempy/fhempy/commit/006eaac232342f179c2b4c4a1b0746970a74af80))

- Update controls
  ([`c16b02d`](https://github.com/fhempy/fhempy/commit/c16b02d240638078ce1a846b0efc053e229bf6ab))

- Update controls
  ([`71e280d`](https://github.com/fhempy/fhempy/commit/71e280dacebc377218dacb715bf05c0eb60a851a))

- Update controls
  ([`f051427`](https://github.com/fhempy/fhempy/commit/f0514276d6b13b26b12e810cbf75685cd5cfcef4))

- Update controls
  ([`b96b783`](https://github.com/fhempy/fhempy/commit/b96b783e3b5a2f5bcfe125c1c992e5f85aad2248))

- Update controls
  ([`ae0d620`](https://github.com/fhempy/fhempy/commit/ae0d6205e3becbfbc3f089f3ef05cf22e44817d9))

- Update controls
  ([`b1da53f`](https://github.com/fhempy/fhempy/commit/b1da53fa2a253da511bc1289dc8e6e5044cacc95))

- Update controls
  ([`0c970ec`](https://github.com/fhempy/fhempy/commit/0c970ec0ac5af4a86b649f91753e048559834bae))

- Update controls
  ([`909cfe4`](https://github.com/fhempy/fhempy/commit/909cfe4e0d2fbaf40c420bc4024ba97bfe9f0702))

- Update controls
  ([`07ceb34`](https://github.com/fhempy/fhempy/commit/07ceb34f90f46a54e5f8577cd5eaee3fa8440d4a))

- Update controls
  ([`a889cf8`](https://github.com/fhempy/fhempy/commit/a889cf818495a33f19b40888bbd792e5b92e4c0c))

- Update controls
  ([`3cf277c`](https://github.com/fhempy/fhempy/commit/3cf277c3027e510192d0080954e75d45ca4ce662))

- Update controls
  ([`3e66626`](https://github.com/fhempy/fhempy/commit/3e666267244babe388ab8c68da724ebd6b312560))

- Update controls
  ([`df3c3f7`](https://github.com/fhempy/fhempy/commit/df3c3f76be35524603e55ab1865cdba87ba79ee3))

- Update controls
  ([`a140b77`](https://github.com/fhempy/fhempy/commit/a140b77dafe0a1544fa3f7f82029437091cac710))

- Update controls
  ([`2b47dd1`](https://github.com/fhempy/fhempy/commit/2b47dd1bf94babba90b31a680268db0ed4de139c))

- Update controls
  ([`00fb5b1`](https://github.com/fhempy/fhempy/commit/00fb5b1a637895c8f6f7eec0526f2b03b3bed638))

- Update controls
  ([`a7feb25`](https://github.com/fhempy/fhempy/commit/a7feb25a961402c212dfef5235b410e8514689f7))

- Update controls
  ([`29d0eaf`](https://github.com/fhempy/fhempy/commit/29d0eaf2c69244c6c6b5e76387183d3e73481555))

- Update controls
  ([`328c5d1`](https://github.com/fhempy/fhempy/commit/328c5d1643b8bb3e88282952c46a85f2b5f31550))

- Update controls
  ([`71d37e8`](https://github.com/fhempy/fhempy/commit/71d37e8de15ccdb46e68627982e2e1403703d8ad))

- Update controls
  ([`587a6e3`](https://github.com/fhempy/fhempy/commit/587a6e3fafff63c0a4fc5795e2f0e781c6888c74))

- Update controls
  ([`8f04a40`](https://github.com/fhempy/fhempy/commit/8f04a407cb87c273085b4ba9ae79dbd81234cb45))

- Update controls
  ([`26c764e`](https://github.com/fhempy/fhempy/commit/26c764e3c382a81705806f1193bf8569f7e09d14))

- Update controls
  ([`a05fe81`](https://github.com/fhempy/fhempy/commit/a05fe81fdf10b48b4e067aa9282e2109f9c482ad))

- Update controls
  ([`ba92c55`](https://github.com/fhempy/fhempy/commit/ba92c5557d0982d3712e4c24cca634ee6ae3a82e))

- Update controls
  ([`021610c`](https://github.com/fhempy/fhempy/commit/021610cfe8fa38a141db350d623c347d51e3af74))

- Update controls
  ([`94e39c5`](https://github.com/fhempy/fhempy/commit/94e39c5f318ed495bf60c31eb8674746c0541e74))

- Update controls
  ([`1f0f97e`](https://github.com/fhempy/fhempy/commit/1f0f97e2c1f2f554ed5c57da8d6ade1e1415db27))

- Update controls
  ([`f0ca2cd`](https://github.com/fhempy/fhempy/commit/f0ca2cdb1284a09e9efe13436576a5c4ea742c9e))

- Update controls
  ([`ae63614`](https://github.com/fhempy/fhempy/commit/ae636142b92b2a767c5070f905c57dda3e48c0ac))

- Update controls
  ([`2dca780`](https://github.com/fhempy/fhempy/commit/2dca780fa40ef16163aad22c39029dbd2570c9f9))

- Update controls
  ([`c4d1321`](https://github.com/fhempy/fhempy/commit/c4d1321d2c4a7f29f8b16a09e8237d784f38f19e))

- Update controls
  ([`c68b93c`](https://github.com/fhempy/fhempy/commit/c68b93c947910e7ef2216d0206efceb0d956591f))

- Update controls
  ([`554f5c2`](https://github.com/fhempy/fhempy/commit/554f5c225333f0566540a40e7efefb41b5f6beb7))

- Update controls
  ([`3f4ef0f`](https://github.com/fhempy/fhempy/commit/3f4ef0f90f8251830297709dc98f5817fb6e677d))

- Update controls
  ([`6f7a40f`](https://github.com/fhempy/fhempy/commit/6f7a40f6ab34eabc9e452bb5db351099c2d60e2d))

- Update controls
  ([`0f84541`](https://github.com/fhempy/fhempy/commit/0f84541d908494afb67cedd1681f888e6c65d855))

- Update controls
  ([`fe4c0d5`](https://github.com/fhempy/fhempy/commit/fe4c0d54efdc04cfa0ffb820cdbb652f7a96870c))

- Update controls
  ([`3b3a7fa`](https://github.com/fhempy/fhempy/commit/3b3a7faea979ded5d2afcdfeabeb3a6e2a1ad487))

- Update controls
  ([`d2fe795`](https://github.com/fhempy/fhempy/commit/d2fe7951c73e356f3134cb1a147c02a73715d1e3))

- Update controls
  ([`551440b`](https://github.com/fhempy/fhempy/commit/551440bc5f61724584865a6e89505386a491ce58))

- Update controls
  ([`0d7594f`](https://github.com/fhempy/fhempy/commit/0d7594f2e5a94df737357144c79b7043719f59ad))

- Update controls
  ([`10f2b37`](https://github.com/fhempy/fhempy/commit/10f2b37e99ab35a901a3afeaf8473a99aa346c0d))

- Update controls
  ([`171d05f`](https://github.com/fhempy/fhempy/commit/171d05fecdc1000a865aabde9b7b940714d5139c))

- Update controls
  ([`d87c1e7`](https://github.com/fhempy/fhempy/commit/d87c1e7d5f0f7f4d9a26166253bcf01c73b86300))

- Update controls
  ([`dd1e430`](https://github.com/fhempy/fhempy/commit/dd1e430cb1c3b9eb6b03594c055231171fa572e7))

- Update controls
  ([`3d30eed`](https://github.com/fhempy/fhempy/commit/3d30eed4c5e5b3fd2d597164300857a45e690ae2))

- Update controls
  ([`c7ab798`](https://github.com/fhempy/fhempy/commit/c7ab79878365b3908cf1b58a2dc1168a04656b78))

- Update controls
  ([`fc9ede4`](https://github.com/fhempy/fhempy/commit/fc9ede4690e71d8f6e8734e72fb1381d974e12af))

- Update controls
  ([`6b2e046`](https://github.com/fhempy/fhempy/commit/6b2e04674a071b9d78365050368139cc6172548a))

- Update controls
  ([`fdccf32`](https://github.com/fhempy/fhempy/commit/fdccf32c0addb463ac868180ac4e42e4cb659aa2))

- Update controls
  ([`e2afb0b`](https://github.com/fhempy/fhempy/commit/e2afb0b5b32f896b55122f04a9a37123350bd9df))

- Update controls
  ([`e7539eb`](https://github.com/fhempy/fhempy/commit/e7539eb94b90d3962945ff50ec528797ca664236))

- Update controls
  ([`5fa5261`](https://github.com/fhempy/fhempy/commit/5fa5261ef3eacc356199f99f98f93f2f33653aad))

- Update controls
  ([`e07e1eb`](https://github.com/fhempy/fhempy/commit/e07e1ebd306294566af0e1d5d0fbd5592ba22f72))

- Update controls
  ([`1fa7794`](https://github.com/fhempy/fhempy/commit/1fa77942fb22cfce9fcc8a7a2be5e72dca06262b))

- Update controls
  ([`553f64e`](https://github.com/fhempy/fhempy/commit/553f64e96c3c052256d7f16d54f9b4de64b11201))

- Update controls
  ([`f4fc5f4`](https://github.com/fhempy/fhempy/commit/f4fc5f49fade9fa80acb988f738df9e1198e9526))

- Update controls
  ([`2ff9d21`](https://github.com/fhempy/fhempy/commit/2ff9d21905986eef4604da0cea3c27afd1d304a5))

- Update controls
  ([`254443f`](https://github.com/fhempy/fhempy/commit/254443f16c7198238c4eb8ebe3ae704b31bfe2c8))

- Update controls
  ([`cea6119`](https://github.com/fhempy/fhempy/commit/cea6119897f83899144b8bd7f4dc5c70ee64c2a0))

- Update controls
  ([`2aa48be`](https://github.com/fhempy/fhempy/commit/2aa48be75108d6f5b47e5a711ee705c1661cc68a))

- Update controls
  ([`b09ccef`](https://github.com/fhempy/fhempy/commit/b09ccef0c03f44c2230f0c551d08b7f0aa7c5377))

- Update controls
  ([`a3f2dac`](https://github.com/fhempy/fhempy/commit/a3f2dacbe4757113817c9532859438b2484be935))

- Update controls
  ([`030e102`](https://github.com/fhempy/fhempy/commit/030e1021748f8bca186b590063f9566286ad9b6c))

- Update controls
  ([`6c035b7`](https://github.com/fhempy/fhempy/commit/6c035b758ac97092f264c33dd84b7d4ede7c42de))

- Update controls
  ([`276f594`](https://github.com/fhempy/fhempy/commit/276f5947ee63ddab1b43670fa6bf3ce0bb6ccd74))

- Update controls
  ([`b0bd831`](https://github.com/fhempy/fhempy/commit/b0bd8319543ef5c27cd495595a43b9f1e7708f08))

- Update controls
  ([`d139e2f`](https://github.com/fhempy/fhempy/commit/d139e2fb19de73ba0ece4d7b75015a83ce734c0d))

- Update controls
  ([`3e4fb25`](https://github.com/fhempy/fhempy/commit/3e4fb25a4d6f8856139975c3e60c19c84e17140c))

- Update controls
  ([`b43d8de`](https://github.com/fhempy/fhempy/commit/b43d8deb274ac4e32854f375664c44ab25fde808))

- Update controls
  ([`ab3baa1`](https://github.com/fhempy/fhempy/commit/ab3baa187c55b8eddc215646bfe2893eaa2923ff))

- Update controls
  ([`a3427e6`](https://github.com/fhempy/fhempy/commit/a3427e61dec6a8161d62beb4c7d0e5ad62c0a731))

- Update controls
  ([`df19a35`](https://github.com/fhempy/fhempy/commit/df19a35a3a2d9333a2673fe820ca09da941ab9eb))

- Update controls
  ([`f18ff8a`](https://github.com/fhempy/fhempy/commit/f18ff8adab923f2cfd5faaf4b548d527a149146e))

- Update controls
  ([`fb01f45`](https://github.com/fhempy/fhempy/commit/fb01f45d01657d90b73ddf22e11c948e44b5c7d2))

- Update controls
  ([`4cd400e`](https://github.com/fhempy/fhempy/commit/4cd400e1bb574febb9e110445cdee90d7145d59d))

- Update controls
  ([`b79dcf2`](https://github.com/fhempy/fhempy/commit/b79dcf215c29fa7b8a0e031593c2ea5b391befb6))

- Update controls
  ([`4fb08ec`](https://github.com/fhempy/fhempy/commit/4fb08ecd1506e20de15c60ae200597af8c6da870))

- Update controls
  ([`67dfc23`](https://github.com/fhempy/fhempy/commit/67dfc2344c47bb4ad62ecb9d311eb364963cc87a))

- Update controls
  ([`d1c4502`](https://github.com/fhempy/fhempy/commit/d1c4502ba1a0a45c2e2bc3658670ea87944474a2))

- Update controls
  ([`ab7643c`](https://github.com/fhempy/fhempy/commit/ab7643c2060b80d1110a3ab1a2e62bd228552e6d))

- Update controls
  ([`5727798`](https://github.com/fhempy/fhempy/commit/57277988b360b9d7b0ebe6854e0bd0f981e6b93c))

- Update controls
  ([`a3758fa`](https://github.com/fhempy/fhempy/commit/a3758facffb5d145d051c4166ad554bb71036695))

- Update controls
  ([`597ca03`](https://github.com/fhempy/fhempy/commit/597ca037b44cf446d4b23bb0967a7f0ae191a332))

- Update controls
  ([`62a8054`](https://github.com/fhempy/fhempy/commit/62a8054516f582383bc65857067455c60d808d73))

- Update controls
  ([`89b7e07`](https://github.com/fhempy/fhempy/commit/89b7e0788a3ba591022ce4ea079889f5aad093e3))

- Update controls
  ([`069587b`](https://github.com/fhempy/fhempy/commit/069587b327a16ae8c556e069d798a2ba1399ae9c))

- Update controls
  ([`d9cb6a6`](https://github.com/fhempy/fhempy/commit/d9cb6a61a6e75f966573d10bae6c3bb234903cd6))

- Update controls
  ([`f3474b4`](https://github.com/fhempy/fhempy/commit/f3474b46234c0525d23804f6e870ed54e81c2864))

- Update readme to specify supported devices
  ([`bc1ca28`](https://github.com/fhempy/fhempy/commit/bc1ca28fc3c277dadd050a088f3bccf5d3f4a006))

- **admin**: Checkout development after release
  ([`75ae44a`](https://github.com/fhempy/fhempy/commit/75ae44a9edb6189c796173ac5f5720e3dd7d77f8))

- **admin**: Update release script
  ([`02288bd`](https://github.com/fhempy/fhempy/commit/02288bd332219ffd6ae08613edd9f6b8dc95a7ab))

- **fhempy**: Show downloads per month
  ([`5173340`](https://github.com/fhempy/fhempy/commit/5173340eead9c680e59ee267a404997971819b1d))

- **googlecast**: Update play command
  ([`3a03191`](https://github.com/fhempy/fhempy/commit/3a031910a626d76d41ea91ea9da29122c61b59e7))

- **tuya_cloud**: Clarify readme
  ([`2c9b282`](https://github.com/fhempy/fhempy/commit/2c9b282a89bbe4414a855aef4e97bef5f89d30de))

- **tuya_cloud**: Update readme
  ([`263da1a`](https://github.com/fhempy/fhempy/commit/263da1aa090d231a265d9318cfb5823e4e50dba5))

### Features

- **eq3bt**: Support wndOpnTime/Temp, eco/cmftTemp
  ([`107805f`](https://github.com/fhempy/fhempy/commit/107805fd5d85fde76a49e2fabe1994943d27a169))

- **erelax_vaillant**: Add away, manual readings
  ([`2e49418`](https://github.com/fhempy/fhempy/commit/2e494188b5e5c84603e2994bf4cb977b33b4c586))

- **erelax_vaillant**: Support erelax vaillant
  ([`0c7f12c`](https://github.com/fhempy/fhempy/commit/0c7f12c7f8709687cdf2d477b055c03bb3c6e38a))

- **erelax_vaillant**: Support home/away
  ([`b29edde`](https://github.com/fhempy/fhempy/commit/b29eddeb16eb50c86f22eceb7cd8b2277e87f718))

- **fhempy**: Add gen_fhemdev_name fct
  ([`6cf9829`](https://github.com/fhempy/fhempy/commit/6cf9829124d6c3f759360b176be34510b319b7c7))

- **fhempy**: Add new devices to room/group
  ([`c197110`](https://github.com/fhempy/fhempy/commit/c197110a26df50acea79ae9abdac7832ac0182f6))

- **fhempy**: Support init_done
  ([`c807582`](https://github.com/fhempy/fhempy/commit/c80758235165e50f9256cc060db2930a5b97b738))

- **fhempy**: Update to asynczeroconf
  ([`7b319e3`](https://github.com/fhempy/fhempy/commit/7b319e347601634894c458c7ac2b3782b99dee5e))

- **fhempy**: Use fhempy room instead of hidden
  ([`ae2ffdc`](https://github.com/fhempy/fhempy/commit/ae2ffdc9672e467d0ae68294acb6b79b559c8a04))

- **googlecast**: Update libraries ([#25](https://github.com/fhempy/fhempy/pull/25),
  [`856eeac`](https://github.com/fhempy/fhempy/commit/856eeac940659974458b323c6aa2d266a576040d))

working with pychromecast==9.2.0 and youtube_dl>=2021.06.06 tested. if spotify should work a
  modification must be made in base library controller spotify.py as followed: ``` """ Controller to
  interface with Spotify. """ import logging import threading import requests import json

from . import BaseController from ..config import APP_SPOTIFY from ..error import LaunchError

APP_NAMESPACE = "urn:x-cast:com.spotify.chromecast.secure.v1" TYPE_GET_INFO = "getInfo"
  TYPE_GET_INFO_RESPONSE = "getInfoResponse" #TYPE_SET_CREDENTIALS = "setCredentials"
  #TYPE_SET_CREDENTIALS_ERROR = "setCredentialsError" #TYPE_SET_CREDENTIALS_RESPONSE =
  "setCredentialsResponse" TYPE_ADD_USER = "addUser" TYPE_ADD_USER_RESPONSE = "addUserResponse"
  TYPE_ADD_USER_ERROR = "addUserError"

# pylint: disable=too-many-instance-attributes class SpotifyController(BaseController):
  """Controller to interact with Spotify namespace."""

def __init__(self, access_token=None, expires=None): super().__init__(APP_NAMESPACE, APP_SPOTIFY)

self.logger = logging.getLogger(__name__) self.session_started = False self.access_token =
  access_token self.expires = expires self.is_launched = False self.device = None
  self.credential_error = False self.waiting = threading.Event()

def receive_message(self, _message, data: dict): """ Handle the auth flow and active player
  selection.

Called when a message is received. """ if data["type"] == TYPE_GET_INFO_RESPONSE: self.device =
  data["payload"]["deviceID"] self.client = data["payload"]["clientID"] headers = { 'authority':
  'spclient.wg.spotify.com', 'authorization': 'Bearer {}'.format(self.access_token), 'content-type':
  'text/plain;charset=UTF-8' }

request_body = json.dumps({'clientId': self.client, 'deviceId': self.device})

response = requests.post('https://spclient.wg.spotify.com/device-auth/v1/refresh', headers=headers,
  data=request_body) json_resp = response.json() self.send_message({ "type": TYPE_ADD_USER,
  "payload": { "blob": json_resp["accessToken"], "tokenType": "accesstoken" } }) if data["type"] ==
  TYPE_ADD_USER_RESPONSE: self.is_launched = True self.waiting.set()

if data["type"] == TYPE_ADD_USER_ERROR: self.device = None self.credential_error = True
  self.waiting.set() return True

def launch_app(self, timeout=10): """ Launch Spotify application.

Will raise a LaunchError exception if there is no response from the Spotify app within timeout
  seconds. """

if self.access_token is None or self.expires is None: raise ValueError("access_token and expires
  cannot be empty")

def callback(): """Callback function""" self.send_message({"type": TYPE_GET_INFO, "payload": {}})

self.device = None self.credential_error = False self.waiting.clear()
  self.launch(callback_function=callback)

counter = 0 while counter < (timeout + 1): if self.is_launched: return self.waiting.wait(1) counter
  += 1

if not self.is_launched: raise LaunchError( "Timeout when waiting for status response from Spotify
  app" )

# pylint: disable=too-many-locals def quick_play(self, **kwargs): """ Launches the spotify
  controller and returns when it's ready. To actually play media, another application using spotify
  connect is required. """ self.access_token = kwargs["access_token"] self.expires =
  kwargs["expires"]

self.launch_app(timeout=20) ```

- **googlecast**: Update to pychromecast 9.1.1
  ([`fdaab50`](https://github.com/fhempy/fhempy/commit/fdaab50f99006806464603a2ecfd2f4adf137967))

- **meross**: Support meross on/off
  ([`d08c927`](https://github.com/fhempy/fhempy/commit/d08c927361771164d8dc7665e0687fdc3420e777))

- **miflora**: Change conductivity to fertility
  ([`6d27f47`](https://github.com/fhempy/fhempy/commit/6d27f47f196c889c0c80cbaf0f5fcf2af0c2ae51))

- **mitemp2**: Test version of mitemp2
  ([`31e17a4`](https://github.com/fhempy/fhempy/commit/31e17a4e439ab92463659c20c0e494cd33f85947))

- **ring**: Update library to 0.7.1 ([#24](https://github.com/fhempy/fhempy/pull/24),
  [`9aa2360`](https://github.com/fhempy/fhempy/commit/9aa236079a81f483294be41e0a84a167b2ae5bed))

Version 0.7.1 tested since release and workin with fhempy

- **ring**: Update to latest ring_doorbell lib
  ([`a7295ca`](https://github.com/fhempy/fhempy/commit/a7295ca3fcfb3e6f62cdcc969556b79f8198f468))

- **seatconnect**: Bugfixing ([#39](https://github.com/fhempy/fhempy/pull/39),
  [`a5996f5`](https://github.com/fhempy/fhempy/commit/a5996f557c12ce4a7390faee31d0cbaeb05dbe71))

- **seatconnect**: First Version of seatconnect ([#35](https://github.com/fhempy/fhempy/pull/35),
  [`124f715`](https://github.com/fhempy/fhempy/commit/124f71588f3bd54e20118baf37029760809cdfe8))

- **seatconnect**: Integration of Timer Schedule for Climatisation
  ([#38](https://github.com/fhempy/fhempy/pull/38),
  [`f3a130d`](https://github.com/fhempy/fhempy/commit/f3a130d92948ce9eaa5cb65c61ce7e68c7049251))

* First Version of seatconnect

* Bug Climatisation and first integration of Timer

* seprated schedule timer

* added climatisation description

* timer configuration formated

* climatisation temp from int to float

- **skodaconnect**: Add honk and flash support
  ([`623c3d3`](https://github.com/fhempy/fhempy/commit/623c3d3bef608edfa0ed5c00f157e8f90fcc908d))

- **skodaconnect**: Add skoda connect support
  ([`ab507e8`](https://github.com/fhempy/fhempy/commit/ab507e872293014fedad786bf5d85c4e82eb36a4))

- **skodaconnect**: Change vehicle.update() to connection.update(), add UpdateInterval, add
  UpdateReading, add ForceUpdate, add missing set_ commands,
  ([`1de20c3`](https://github.com/fhempy/fhempy/commit/1de20c34fe61541d42a1628a05b6b526aa439698))

- **tuya**: Support another heating device
  ([`8843138`](https://github.com/fhempy/fhempy/commit/884313823231407a2155518cc01d04930246313c))

- **tuya**: Support miio lib 0.5.5.2
  ([`88fb98b`](https://github.com/fhempy/fhempy/commit/88fb98bdd7e9f73bff231e64236832685e12f47b))

- **tuya**: Support unknown tuya devices
  ([`d42d30d`](https://github.com/fhempy/fhempy/commit/d42d30d2f91b4266eabf13a8e0985a24dee10f32))

- **tuya**: Update to latest tinytuya lib
  ([`0edc476`](https://github.com/fhempy/fhempy/commit/0edc476557bf54da6c7775b0101b68eb35894115))

- **tuya_cloud**: Set state for some devices
  ([`de4f07a`](https://github.com/fhempy/fhempy/commit/de4f07a9d47c19c536464670081ef5f80f3789cf))

- **tuya_cloud**: Support all tuya devices
  ([`ddceb85`](https://github.com/fhempy/fhempy/commit/ddceb855fe6758d5884346ea93a6e84a06625c34))

- **tuya_cloud**: Support colorpicker
  ([`fbef95d`](https://github.com/fhempy/fhempy/commit/fbef95d49466342270833adb428b466312ef372c))

- **tuya_cloud**: Support json commands
  ([`fdc9170`](https://github.com/fhempy/fhempy/commit/fdc9170129fb0d45298eb9d3d323169fdba857a0))

- **tuya_cloud**: Use switch_led for state
  ([`a5f7e65`](https://github.com/fhempy/fhempy/commit/a5f7e659af1ba32ae9f15567f061122a6312c22c))

- **upnp**: Update upnp library
  ([`f2c5120`](https://github.com/fhempy/fhempy/commit/f2c512079c665e8dd84c1efa288b08873cc98fed))

- **xiaomi_gateway3**: Support motion sensor
  ([`478db7a`](https://github.com/fhempy/fhempy/commit/478db7ad578ae6fef5a18066b2a4058fe561f745))

- **xiaomi_gateway3**: Support sensor_wleak.aq1
  ([`bc8cf61`](https://github.com/fhempy/fhempy/commit/bc8cf6183bb4568b5f47b98e07669e3e8cda4f4e))

- **xiaomi_gateway3**: Update to latest version
  ([`9643837`](https://github.com/fhempy/fhempy/commit/96438373925c4c583dfbe4a9d8433fbc98aa678a))

- **xiaomi_gateway3**: Update xg3 library
  ([`62352da`](https://github.com/fhempy/fhempy/commit/62352da7581f1f338d34078ebfc2822fd38e217a))

### Refactoring

- *****: Sort imports
  ([`ed84897`](https://github.com/fhempy/fhempy/commit/ed84897fca897f01b6fc87a3ec5b25a9bb9eeef8))


## v0.1.38 (2021-01-28)

### Bug Fixes

- Loop
  ([`b968e3d`](https://github.com/fhempy/fhempy/commit/b968e3d97485a7d3b216edaaad772236052bc28a))

- Need module
  ([`de7c2fa`](https://github.com/fhempy/fhempy/commit/de7c2fac248ec45ae1bb21e188cc86d251aab741))

- Param is optional
  ([`6112d9a`](https://github.com/fhempy/fhempy/commit/6112d9a7da98dff9ce14dad6b14218296a917e05))

- Pychromecast min version
  ([`8a58a53`](https://github.com/fhempy/fhempy/commit/8a58a5374c25ffcaf1f3c9a9f37b5ebb83272d96))

- Str concat int
  ([`c693afb`](https://github.com/fhempy/fhempy/commit/c693afbc131e4f53db0f6a8efa8aba436c670a20))

- **admin**: Another try
  ([`e592500`](https://github.com/fhempy/fhempy/commit/e592500ba431e5bd112e594f38b9a96f2bb0e65d))

- **eq3bt**: Fix set temperatureOffset
  ([`429afcd`](https://github.com/fhempy/fhempy/commit/429afcd4f61f17b248dce60161d7418ec5770a54))

- **fhempy**: Set IODev after CommandDefine
  ([`b1a1299`](https://github.com/fhempy/fhempy/commit/b1a12993b76cebe3949f510add7a7e1857b91869))

- **readme**: Another fix
  ([`fc11bc4`](https://github.com/fhempy/fhempy/commit/fc11bc4426023161c219b2ea7b3daedf9f9696a6))

- **release**: Hopefully fix release script
  ([`cea2a16`](https://github.com/fhempy/fhempy/commit/cea2a165abd64ac7410ecb387dbf1d36f50cb468))

- **release**: One more try to get gh token working
  ([`f7f0f04`](https://github.com/fhempy/fhempy/commit/f7f0f04443b9b2a05d05dbb8bd76cc46132a8f70))

- **setup**: Fix excludes in manifest
  ([`9c3b255`](https://github.com/fhempy/fhempy/commit/9c3b255e90fbc8c8f0ab11a85531795c6239fd84))

- **xiaomi_gateway3**: Add import time
  ([`7ef7a9e`](https://github.com/fhempy/fhempy/commit/7ef7a9ecabb2e8f765f6e1223bcaaaed365c6644))

- **xiaomi_gateway3**: Add missing imports
  ([`b54aa4a`](https://github.com/fhempy/fhempy/commit/b54aa4a2529f1c7c23c3bfbb457c05790dcc0014))

- **xiaomi_gateway3**: Remove unused imports
  ([`1758909`](https://github.com/fhempy/fhempy/commit/175890932f4efeeedba79ae6b2d1dfe81839abcc))

- **xiaomi_gateway3**: Set last_update on update
  ([`146487d`](https://github.com/fhempy/fhempy/commit/146487daf69f9ed5219043c444fdfbac9f90021c))

### Chores

- Add controls update script
  ([`a08d81e`](https://github.com/fhempy/fhempy/commit/a08d81e4258ec907ce723f43d81ec61445e5af00))

- Add info for .env
  ([`531e4b8`](https://github.com/fhempy/fhempy/commit/531e4b8e952c1135ec34977ce9ad594ca03e52a8))

- Add message to git merge
  ([`37dc281`](https://github.com/fhempy/fhempy/commit/37dc281e9f16c55ec6ad511686dd56277756a20d))

- Prepare release scripts
  ([`ba3e51f`](https://github.com/fhempy/fhempy/commit/ba3e51fca7e549bbd4d632488aa753a49bdb8859))

- Update controls
  ([`e3b801c`](https://github.com/fhempy/fhempy/commit/e3b801ce9bdc27dcd551bf329b59e73131c157b9))

- Update controls
  ([`0536e1a`](https://github.com/fhempy/fhempy/commit/0536e1aebd81ce0b8424d23a0c7dc81626035ca0))

- Update controls
  ([`e4ab8ac`](https://github.com/fhempy/fhempy/commit/e4ab8ac071fb82e42fe7257c7010eb4adc2b36ee))

- Update controls
  ([`a792112`](https://github.com/fhempy/fhempy/commit/a792112f5f8f5e39eae7cd3f00f57337c797e1a5))

- Update controls
  ([`7c905ff`](https://github.com/fhempy/fhempy/commit/7c905ff0913e39083c65674f3681e549f08b3734))

- Update controls
  ([`a60d32a`](https://github.com/fhempy/fhempy/commit/a60d32a21fb599b5b4913c3f2595984c071b49df))

- Update controls
  ([`d8db6b2`](https://github.com/fhempy/fhempy/commit/d8db6b298ec78ac1c03722f30cf62c941aa188bc))

- Update controls
  ([`3c8a3d4`](https://github.com/fhempy/fhempy/commit/3c8a3d442734e5d064b638252226e7be77cafede))

- Update controls
  ([`7fbf8cb`](https://github.com/fhempy/fhempy/commit/7fbf8cbd3dabc56374993a5ab8b7add46e899c86))

- Update controls
  ([`01e5c16`](https://github.com/fhempy/fhempy/commit/01e5c16e703aef16c436eeefa3662c14103a6640))

- Use patch level for rls, fix .env usage
  ([`57389f1`](https://github.com/fhempy/fhempy/commit/57389f18cd813636768c6620fcae3bb61458efc3))

### Documentation

- Remove useless stuff
  ([`7401907`](https://github.com/fhempy/fhempy/commit/74019075190fb53b2cc7fdf6e4721360a698974e))

### Features

- New reading pairing on/off
  ([`ee42b9c`](https://github.com/fhempy/fhempy/commit/ee42b9c1dc822993ee882e94be056b311f87bd8e))

- **tuya**: Add keep_connected attr
  ([`b2c1ca4`](https://github.com/fhempy/fhempy/commit/b2c1ca47cf1b7adda9eb86731f21e0f755cf3dcd))
