# The Lost Manuscript

A standalone retro platformer. All pixel sprites and scenery are drawn in code;
no downloaded assets are needed. The original game outside this folder is unchanged.
The game launches fullscreen with the original pixel-art proportions preserved;
press Escape to quit.

The bundled MP3 in this folder provides background music. The opening cutscene
is silent; streets start at **0:18**, sewers at **0:32**, and palace at **1:13**.
Music continues through the prison, control room, subway, and ending without
seeking again. Same-level retries do not interrupt it. Restarting with R silences
the intro and restarts the streets cue afterward. Keep the MP3 beside `music.py`.
If the track or an audio device is unavailable, the game runs without music and
prints a warning.

From the repository root, with Python 3.10 or newer:

```powershell
python -m pip install -r .\GAME\requirements.txt
python .\GAME\game.py
```

## Controls

- A/D or Left/Right: move.
- Space, W, or Up: jump. Release and press again for a double jump.
- F: toggle the flashlight (off by default); aim with the mouse. Walls block
  the beam. Its powerful, wide beam reaches 320 world pixels, enough to reveal
  the next landing when aimed toward it. Restarting resets the flashlight to off.
- Left-click while the light is on: stun a ghost in the beam for **3 seconds**.
  Each ghost can be stunned only **three times per attempt**.
- Hold Shift: sneak slowly, giving ghosts more time before they spot you.
  In the subway station, Shift instead **sprints** for the last train.
- E, S, or Down: interact with objectives or enter/leave a closet. While hidden,
  movement and flashlight stuns are disabled, and ghosts cannot detect you.
- Enter: skip the current cutscene.
- R: restart the expedition. Escape: quit.

## Expedition

The opening shows your hooded friend offering the manuscript before ghosts
abduct him. All story scenes animate automatically, temporarily lock movement,
and can be skipped without losing progression. Cutscenes use consistent scene
lighting, independent of your flashlight setting or mouse aim.

1. **Ruined streets:** a longer precision course with narrow landings, wide gaps,
   steep elevation changes, and broken metal. Time your second jump carefully.
   Reaching the manhole triggers a zoomed scene of ghosts pulling you underground.
2. **Sewers:** even narrower platforms above deadly water, larger gaps, overhead
   debris, and spikes near the exit. A camera flythrough shows your friend being
   carried into the ghost palace before returning control at the sewer entrance.
   If your flashlight is off, an entrance textbox stays visible until you press F
   to turn it on.
3. **Ghost palace:** shelves, arches, candles, partitions and usable closets.
   Ghosts have short, forward-facing, wall-blocked vision. After **10 seconds of
   active patrol**, they sleep for **4 seconds**; sleep and stuns pause patrolling.
   Sleeping/stunned ghosts are harmless. Recover the manuscript at the far right,
   then return to the left entrance to reach the prison.
4. **Lava prison:** a camera reveal shows your friend caged over a lava pit.
   The cage lever starts locked below a floor hatch. Sneak past the guards and
   enter the **CONTROL** door beside it with E.
   - **Control room detour:** sneak through another guarded corridor with closets
     to reach the red button at the far right. Press E nearby, or left-click the
     button while standing near it. A cutscene shows the prison floor opening
     and the lever rising. The alarm starts a chase: return to the left door and
     press E to get back to the prison. The original prison guards retain their
     positions and used stuns while you are away.
   - Back in the prison, use the now-raised lever with E. It extends a safe landing
     bridge and drops the cage onto it in a cutscene. Your freed friend follows
   your actual route with a short delay, including your jumps. Releasing the cage
   wakes the guards and starts a chase: alarmed ghosts follow running noise and
   float through walls and over gaps. Closets and quiet sneaking still conceal
   you, and flashlight stuns still work. Lead your friend across the lava platforms
   into the subway shaft. Once he is close enough, you both drop into the station
   automatically (E also works).
5. **Subway station:** you both drop down a shaft into a new playable station.
   Descend the stairs, hold Shift to sprint along the platform, and run into the
   open train door at the far right. Ghosts follow you into the station, and the
   last train leaves in **12 seconds of gameplay** (cutscenes pause the timer).
   Boarding is automatic once your friend is close enough. Used stun allowances
   carry over from the prison. The doors close, the train pulls away, and a longer
   ending shows the ride, sunrise arrival, and your reunion back in the city.

Ghost alert bars indicate detection; a full bar or touching a ghost costs the
attempt. Death restarts the current level, resetting ghost stun allowances and
any local rescue progress; dying in the palace also resets the manuscript.
In the station, death or missing the train restarts that station with your friend
already rescued and a fresh departure timer.
Control-room death resets its button and alarm, so you must press the button
again. Once you escape back to the prison, the lever unlock is kept through
prison retries. R resets the whole quest, including the button/lever unlock.
In the sewers, ghost palace, and control room, only a small light circle around the explorer and
the mouse-aimed flashlight beam reveal the world. Everything else is completely
black. Light gradually fades toward the beam's edges and far end, and the
explorer's light circle also has a soft edge. Turning off the flashlight leaves
only that circle; walls block the beam, and the HUD remains readable. The streets
and lava prison retain dim ambient visibility, while the station is well lit.

Run the focused tests from the repository root:

```powershell
python -B -m unittest -v GAME.test_game
```
