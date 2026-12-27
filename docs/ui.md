# User interface

Not imported, except that the importer searches `ui.dat` for textures. The interface is made with Scaleform GFx 4, which plays Flash movies.

| In `ui.dat`, below `ui/` | Contents |
|---|---|
| `GFx_DA/Data/*.gfx` | 68 exported movies, what the game plays |
| `GFx_DA/*.swf` | 67 Flash movies they were made from |
| `GFx_DA/Data/rsc/` | Images: items, weapons, characters, level thumbnails |
| `GFx_DA/Data/rsc/video/` | [Videos](cinematics.md#videos), 1.1 of the archive's 1.3 GB |
| `Config/<language>/fontconfig.txt` | Fonts per language |
| `Config/Table.ini` | Connects texts of the movies with the string tables: `tr "Default_Text0" = "8010000"` |
| `GFx_DA/Data/rsc/xml/uiMenu.xml` | Which menu entry calls which function, such as `sendClickMainMenuGachabutton` |

The files have Flash version 11, except one with 9 and one with 15. The code in them is ActionScript 3 with the GreenSock library for animation. Because the original `.swf` files are included, a Flash decompiler such as JPEXS should open
them; that was not tried here. `mainmenu`, `underbar` and `underbar_v1` have no `.swf`; `empty` and `menus_v1` have no `.gfx`.

The studio's export tool `gfxexport.exe` and its batch files are in the archive too. They show how a movie was made:

```
gfxexport.exe AchievePopup.swf -ptresize mult4 -i DDS -share_images -pack -qh -d Data
```

What the movies show in play is controlled by [tables](game-data.md). `gfxnumberinfo` (1,823 rows) has for each element its path in the movie (`score_TDM.lefrScoreMc.scoreMc.no2`), a name for the
program, the modes in which it appears (`TDM TTM DM EM SM BW TUT`), and a Korean description. It is the best index of the display in play.

Icons in the tables are written as `rsc/item/weapon/ACR_BASIC_01.png`; add `ui/GFx_DA/Data/` in front.

Six elements show web pages, listed in `web_service`: the start page, events, a banner, news and two rankings. Their servers are gone.
