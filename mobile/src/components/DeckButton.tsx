import { MaterialIcons } from '@expo/vector-icons';
import * as Haptics from 'expo-haptics';
import React, { useEffect, useRef, useState } from 'react';
import { Animated, Image, PanResponder, Pressable, StyleSheet, Text, View } from 'react-native';

import type { ButtonConfig, StateUpdateMessage } from '../../../shared/protocol';
import { theme } from '../theme/tokens';

interface DeckButtonProps {
  button?: ButtonConfig;
  buttonState?: StateUpdateMessage['state'];
  appIconUri?: string;
  isAppRunning?: boolean;
  width: number;
  height: number;
  isFlashingError: boolean;
  isFlashingSuccess?: boolean;
  disabled: boolean;
  onPress: (button: ButtonConfig) => void;
  onLongPress: (button: ButtonConfig) => void;
  onSetVolumeLevel?: (button: ButtonConfig, level: number) => void;
}

type MaterialIconName = keyof typeof MaterialIcons.glyphMap;

const CAT_COLOR: Record<string, string> = {
  hotkey: theme.colors.catHotkey,
  media: theme.colors.catMedia,
  type_text: theme.colors.catText,
  open_target: theme.colors.catUrl,
  system: theme.colors.catSystem,
  run_script: theme.colors.catScript,
  folder: theme.colors.catFolder,
  page_switch: theme.colors.accent,
};

function hexToRgba(hex: string, alpha: number): string {
  const clean = hex.replace('#', '');
  if (clean.length !== 6) return `rgba(255, 255, 255, ${alpha})`;
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function mixHex(baseHex: string, tintHex: string, ratio: number): string {
  const parse = (h: string) => {
    const clean = h.replace('#', '');
    if (clean.length !== 6) return [22, 25, 34];
    return [
      parseInt(clean.slice(0, 2), 16),
      parseInt(clean.slice(2, 4), 16),
      parseInt(clean.slice(4, 6), 16),
    ];
  };
  const [br, bg, bb] = parse(baseHex);
  const [tr, tg, tb] = parse(tintHex);
  const r = Math.round(br * (1 - ratio) + tr * ratio);
  const g = Math.round(bg * (1 - ratio) + tg * ratio);
  const b = Math.round(bb * (1 - ratio) + tb * ratio);
  return `#${[r, g, b].map((v) => v.toString(16).padStart(2, '0')).join('')}`;
}

function resolveMaterialIcon(raw: string): MaterialIconName {
  const normalized = raw.replace(/_/g, '-').toLowerCase();
  if (normalized in MaterialIcons.glyphMap) {
    return normalized as MaterialIconName;
  }
  if (raw in MaterialIcons.glyphMap) {
    return raw as MaterialIconName;
  }
  return 'touch-app';
}

function formatDurationClock(totalSeconds: number): string {
  const sec = Math.max(0, Math.floor(totalSeconds));
  const hrs = Math.floor(sec / 3600);
  const mins = Math.floor((sec % 3600) / 60);
  const secs = sec % 60;
  const pad = (n: number) => String(n).padStart(2, '0');
  if (hrs > 0) {
    return `${hrs}:${pad(mins)}:${pad(secs)}`;
  }
  return `${pad(mins)}:${pad(secs)}`;
}

function liveMetricColor(metric: string): string {
  if (metric === 'cpu' || metric === 'system_vitals' || metric === 'battery') return theme.colors.success;
  if (metric === 'ram' || metric === 'counter') return theme.colors.warning;
  if (metric === 'now_playing') return '#FF375F';
  if (metric === 'calendar') return '#FF453A';
  if (metric === 'pomodoro' || metric === 'audio_hud') return '#FF9F0A';
  if (metric === 'stopwatch' || metric === 'network' || metric === 'weather') return '#38BDF8';
  if (metric === 'world_clock') return '#818CF8';
  if (metric === 'storage') return '#0A84FF';
  if (metric === 'uptime') return '#BF5AF2';
  return theme.colors.text;
}

export function DeckButton({
  button,
  buttonState,
  appIconUri,
  isAppRunning,
  width,
  height,
  isFlashingError,
  isFlashingSuccess = false,
  disabled,
  onPress,
  onLongPress,
  onSetVolumeLevel,
}: DeckButtonProps) {
  const scaleAnim = useRef(new Animated.Value(1)).current;
  const shakeAnim = useRef(new Animated.Value(0)).current;
  const [imageFailed, setImageFailed] = useState(false);
  const timerMetric =
    button?.action.type === 'live_info' ? String(button.action.params.metric ?? '') : '';
  const isTimerRunning =
    (timerMetric === 'stopwatch' || timerMetric === 'pomodoro') && Boolean(buttonState?.running);
  const [tickNow, setTickNow] = useState(() => Date.now());

  useEffect(() => {
    if (!isTimerRunning) return;
    setTickNow(Date.now());
    const id = setInterval(() => {
      setTickNow(Date.now());
    }, 250);
    return () => clearInterval(id);
  }, [isTimerRunning, buttonState?._receivedAt]);

  const serverSliderLevel =
    typeof buttonState?.level === 'number'
      ? Math.max(0, Math.min(100, Math.round(buttonState.level)))
      : typeof button?.action.params.level === 'number'
        ? Math.max(0, Math.min(100, Math.round(button.action.params.level)))
        : 50;
  const [sliderLevel, setSliderLevel] = useState(serverSliderLevel);
  const sliderLevelRef = useRef(serverSliderLevel);
  const isDraggingSliderRef = useRef(false);
  const lastDragEndTsRef = useRef(0);
  const lastSentSliderTsRef = useRef(0);
  const lastHapticBucketRef = useRef(Math.floor(serverSliderLevel / 10));

  useEffect(() => {
    if (!isDraggingSliderRef.current && Date.now() - lastDragEndTsRef.current > 450) {
      sliderLevelRef.current = serverSliderLevel;
      setSliderLevel(serverSliderLevel);
    }
  }, [serverSliderLevel]);

  const sliderMetaRef = useRef({
    button,
    width,
    height,
    disabled,
    onSetVolumeLevel,
  });
  sliderMetaRef.current = {
    button,
    width,
    height,
    disabled,
    onSetVolumeLevel,
  };

  const applyTouchLevel = (locX: number, locY: number, isFinal: boolean) => {
    const { button: btn, width: w, height: h, onSetVolumeLevel: sendVol } = sliderMetaRef.current;
    if (!btn) return;
    const isVert = h > w * 1.15;
    const inset = Math.min(12, Math.max(6, Math.round(Math.min(w, h) * 0.08)));
    const ratio = isVert
      ? 1 - (locY - inset) / Math.max(1, h - inset * 2)
      : (locX - inset) / Math.max(1, w - inset * 2);
    const pct = Math.max(0, Math.min(100, Math.round(ratio * 100)));
    sliderLevelRef.current = pct;
    setSliderLevel(pct);

    const bucket = Math.floor(pct / 10);
    if (bucket !== lastHapticBucketRef.current) {
      lastHapticBucketRef.current = bucket;
      void Haptics.selectionAsync();
    }

    const now = Date.now();
    if (sendVol && (isFinal || now - lastSentSliderTsRef.current >= 95)) {
      lastSentSliderTsRef.current = now;
      sendVol(btn, pct);
    }
  };

  const sliderPanResponder = useRef(
    PanResponder.create({
      onStartShouldSetPanResponder: () => !sliderMetaRef.current.disabled,
      onMoveShouldSetPanResponder: () => !sliderMetaRef.current.disabled,
      onPanResponderTerminationRequest: () => false,
      onPanResponderGrant: (evt) => {
        isDraggingSliderRef.current = true;
        void Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
        applyTouchLevel(evt.nativeEvent.locationX, evt.nativeEvent.locationY, false);
      },
      onPanResponderMove: (evt) => {
        applyTouchLevel(evt.nativeEvent.locationX, evt.nativeEvent.locationY, false);
      },
      onPanResponderRelease: () => {
        isDraggingSliderRef.current = false;
        lastDragEndTsRef.current = Date.now();
        const { button: btn, onSetVolumeLevel: sendVol } = sliderMetaRef.current;
        if (btn && sendVol) {
          sendVol(btn, sliderLevelRef.current);
        }
      },
      onPanResponderTerminate: () => {
        isDraggingSliderRef.current = false;
        lastDragEndTsRef.current = Date.now();
        const { button: btn, onSetVolumeLevel: sendVol } = sliderMetaRef.current;
        if (btn && sendVol) {
          sendVol(btn, sliderLevelRef.current);
        }
      },
    })
  ).current;

  useEffect(() => {
    setImageFailed(false);
  }, [appIconUri, button?.icon.value]);

  useEffect(() => {
    if (!isFlashingError) return;
    Animated.sequence([
      Animated.timing(shakeAnim, { toValue: -5, duration: 55, useNativeDriver: true }),
      Animated.timing(shakeAnim, { toValue: 5, duration: 55, useNativeDriver: true }),
      Animated.timing(shakeAnim, { toValue: -3, duration: 50, useNativeDriver: true }),
      Animated.timing(shakeAnim, { toValue: 0, duration: 50, useNativeDriver: true }),
    ]).start();
  }, [isFlashingError, shakeAnim]);

  const minDim = Math.min(width, height);
  const cornerRadius = Math.min(26, Math.round(minDim * 0.24));

  if (!button) {
    return (
      <View
        style={[
          styles.emptySlot,
          { width, height, borderRadius: cornerRadius },
        ]}
      />
    );
  }

  const actionType = button.action.type;
  const isAppTile = actionType === 'switch_app';
  const appIconOpacity = isAppTile && isAppRunning === false ? 0.5 : 1;
  const isVolumeSlider =
    actionType === 'media' && String(button.action.params.command ?? '') === 'set_volume';
  const isVerticalSlider = height > width * 1.15;
  const isToggle = Boolean(button.toggle);
  const isLiveInfo = actionType === 'live_info';
  const isFolder = actionType === 'folder';
  const hasLongPress = Boolean(button.longPressAction);
  const toggleActive = Boolean(buttonState?.active);
  const activeVisual = button.toggle
    ? toggleActive
      ? button.toggle.onState
      : button.toggle.offState
    : null;

  const displayLabel = buttonState?.label ?? activeVisual?.label ?? button.label;
  const displayIcon = activeVisual?.icon ?? button.icon;
  const displayColors = activeVisual?.colors ?? button.colors;
  const metric = String(button.action.params.metric ?? 'clock');
  const widgetStyle = String(button.action.params.widgetStyle ?? '');
  const isWide = width > height * 1.35;
  const isLargeSquare = (button.position.rowSpan ?? 1) >= 2 && (button.position.colSpan ?? 1) >= 2;

  const liveValue =
    isLiveInfo && buttonState?.value !== undefined && buttonState?.value !== null
      ? String(buttonState.value)
      : null;

  const rawImageUri =
    displayIcon.kind === 'image'
      ? displayIcon.value
      : actionType === 'switch_app' && appIconUri
        ? appIconUri
        : null;
  const resolvedImageUri = imageFailed ? null : rawImageUri;

  const catColor = CAT_COLOR[actionType] ?? displayColors.text;
  const isDefaultCap = displayColors.background.toLowerCase() === theme.colors.cap;
  const baseDark = '#151821';

  const cardFill = (() => {
    if (isFlashingError) return mixHex(baseDark, theme.colors.danger, 0.28);
    if (!isDefaultCap) return displayColors.background;
    if (isLiveInfo && (metric === 'now_playing' || widgetStyle === 'apple_music')) {
      return '#1A1118';
    }
    if (isLiveInfo && widgetStyle === 'flip_clock') {
      return '#0E1118';
    }
    if (isLiveInfo && (metric === 'clock' || widgetStyle === 'apple_clock')) {
      return '#111520';
    }
    if (isLiveInfo && (metric === 'calendar' || widgetStyle === 'apple_calendar')) {
      return '#171923';
    }
    if (isLiveInfo && metric === 'world_clock') return '#131624';
    if (isLiveInfo && metric === 'pomodoro') return '#1C1510';
    if (isLiveInfo && metric === 'stopwatch') return '#0F1A22';
    if (isLiveInfo && metric === 'counter') return '#1B1910';
    if (isLiveInfo && metric === 'network') return '#101822';
    if (isLiveInfo && metric === 'storage') return '#111622';
    if (isLiveInfo && metric === 'battery') return '#111B15';
    if (isLiveInfo && metric === 'uptime') return '#171322';
    if (isLiveInfo && metric === 'audio_hud') return '#1D1610';
    if (isLiveInfo && metric === 'weather') return '#102038';
    if (isLiveInfo && metric === 'system_vitals') {
      return '#11161D';
    }
    if (actionType === 'switch_app' || isLiveInfo) return baseDark;
    if (isFolder) return mixHex(baseDark, theme.colors.catFolder, 0.14);
    if (isToggle) {
      return toggleActive ? mixHex(baseDark, displayColors.text, 0.24) : baseDark;
    }
    return mixHex(baseDark, catColor, 0.11);
  })();

  const iconTint = isToggle
    ? toggleActive
      ? displayColors.text
      : theme.colors.muted
    : isDefaultCap
      ? catColor
      : displayColors.text;

  const haloColor = isToggle
    ? hexToRgba(toggleActive ? displayColors.text : '#8f95a1', toggleActive ? 0.24 : 0.08)
    : hexToRgba(iconTint, 0.16);

  const sm = minDim < 68;
  const appIconSize = sm ? 30 : Math.min(44, Math.round(minDim * 0.46));
  const haloSize = isAppTile ? Math.round(minDim * 0.72) : sm ? 32 : Math.round(minDim * 0.48);
  const iconGlyphSize = isAppTile
    ? Math.round(minDim * 0.46)
    : sm
      ? 17
      : Math.min(24, Math.round(minDim * 0.26));

  const animatePress = (toValue: number) => {
    Animated.spring(scaleAnim, {
      toValue,
      useNativeDriver: true,
      speed: 52,
      bounciness: 4,
    }).start();
  };

  const renderAppleWidget = () => {
    // 1. Apple Calendar widget (iOS Dark Mode Calendar + optional 2x2 week strip)
    if (metric === 'calendar' || widgetStyle === 'apple_calendar') {
      const weekday = String(buttonState?.weekday ?? 'TODAY').slice(0, isLargeSquare || isWide ? 9 : 3);
      const day = String(buttonState?.day ?? liveValue ?? new Date().getDate());
      const month = String(buttonState?.month ?? '');
      const week = Array.isArray(buttonState?.week)
        ? (buttonState.week as Array<{ dow: string; day: string; today: boolean }>)
        : [];
      return (
        <View style={styles.appleCalWrap}>
          <View style={styles.appleCalGlow} pointerEvents="none" />
          <View style={styles.appleCalTop}>
            <Text style={styles.appleCalWeekday} numberOfLines={1}>
              {weekday}
            </Text>
            {(isLargeSquare || isWide) && month ? (
              <Text style={styles.appleCalMonthTop} numberOfLines={1}>
                {month.slice(0, 3).toUpperCase()}
              </Text>
            ) : null}
          </View>
          <View style={styles.appleCalBody}>
            <Text
              style={[
                styles.appleCalDay,
                { fontSize: isLargeSquare ? 50 : sm ? 24 : Math.round(minDim * 0.42) },
              ]}
            >
              {day}
            </Text>
          </View>
          {isLargeSquare && week.length === 7 ? (
            <View style={styles.calWeekStrip}>
              {week.map((w, idx) => (
                <View key={`${w.dow}-${idx}`} style={[styles.calWeekCell, w.today && styles.calWeekToday]}>
                  <Text style={[styles.calWeekDow, w.today && { color: '#FFFFFF' }]}>{w.dow}</Text>
                </View>
              ))}
            </View>
          ) : null}
        </View>
      );
    }

    // 2. Flip Clock widget
    if (metric === 'clock' && widgetStyle === 'flip_clock') {
      const timeStr = liveValue ?? '--:--';
      const [hh, mm] = timeStr.includes(':') ? timeStr.split(':') : ['--', '--'];
      return (
        <View style={styles.flipClockWrap}>
          <View style={styles.flipCard}>
            <Text style={[styles.flipDigit, { fontSize: isLargeSquare ? 42 : sm ? 18 : 26 }]}>{hh}</Text>
            <View style={styles.flipHinge} pointerEvents="none" />
          </View>
          <View style={styles.flipCard}>
            <Text style={[styles.flipDigit, { fontSize: isLargeSquare ? 42 : sm ? 18 : 26 }]}>{mm}</Text>
            <View style={styles.flipHinge} pointerEvents="none" />
          </View>
        </View>
      );
    }

    // 3. World Clock widget
    if (metric === 'world_clock') {
      const clocks = Array.isArray(buttonState?.clocks)
        ? (buttonState.clocks as Array<{ label: string; time: string; isDay: boolean; shift: string }>)
        : [
            { label: 'NYC', time: '--:--', isDay: true, shift: '' },
            { label: 'LON', time: '--:--', isDay: true, shift: '' },
            { label: 'TYO', time: '--:--', isDay: false, shift: '' },
          ];
      return (
        <View style={[styles.worldWrap, isLargeSquare && { flexDirection: 'column' }]}>
          <View style={styles.worldGlow} pointerEvents="none" />
          {clocks.slice(0, isWide || isLargeSquare ? 3 : 2).map((c) => (
            <View key={c.label} style={styles.worldCityCard}>
              <View style={styles.worldCityTop}>
                <Text style={styles.worldCityLbl}>{c.label}</Text>
                <MaterialIcons
                  name={c.isDay ? 'wb-sunny' : 'nights-stay'}
                  size={11}
                  color={c.isDay ? '#FFD60A' : '#818CF8'}
                />
              </View>
              <Text style={[styles.worldTime, { fontSize: isLargeSquare ? 20 : 15 }]}>{c.time}</Text>
              {(isLargeSquare || isWide) && c.shift ? (
                <Text style={styles.worldShift}>{c.shift}</Text>
              ) : null}
            </View>
          ))}
        </View>
      );
    }

    // 4. Interactive Pomodoro Focus Timer
    if (metric === 'pomodoro') {
      const running = Boolean(buttonState?.running);
      const done = Boolean(buttonState?.done);
      const totalSec = Math.max(1, Number(buttonState?.totalSeconds ?? 1500));
      const baseRem = Number(
        buttonState?.exactSeconds ?? buttonState?.remainingSeconds ?? totalSec
      );
      const anchorTs = Number(buttonState?._receivedAt ?? tickNow);
      const liveRem = running
        ? Math.max(0, baseRem - Math.max(0, tickNow - anchorTs) / 1000)
        : baseRem;
      const displayRem = Math.ceil(liveRem);
      const timeStr = running ? formatDurationClock(displayRem) : liveValue ?? '25:00';
      const statusTxt = String(buttonState?.label ?? 'READY');
      const pct = running
        ? Math.min(100, Math.max(0, Math.round(((totalSec - liveRem) / totalSec) * 100)))
        : Math.min(100, Math.max(0, Number(buttonState?.progressPct ?? 0)));
      const accent = done ? '#30D158' : '#FF9F0A';
      return (
        <View style={styles.wCardWrap}>
          <View style={[styles.wCornerGlow, { backgroundColor: hexToRgba(accent, 0.2) }]} pointerEvents="none" />
          <View style={styles.wTopRow}>
            <View style={styles.wTagRow}>
              <View style={[styles.wDot, { backgroundColor: running ? '#30D158' : accent }]} />
              <Text style={[styles.wTag, { color: accent }]}>{statusTxt}</Text>
            </View>
            <MaterialIcons name={running ? 'pause-circle-filled' : 'play-circle-filled'} size={15} color={accent} />
          </View>
          <Text style={[styles.wBigMono, { fontSize: isLargeSquare ? 38 : isWide ? 28 : 20 }]}>{timeStr}</Text>
          <View style={styles.vitalTrack}>
            <View style={[styles.vitalFill, { width: `${Math.max(4, pct)}%`, backgroundColor: accent }]} />
          </View>
        </View>
      );
    }

    // 5. Interactive Stopwatch
    if (metric === 'stopwatch') {
      const running = Boolean(buttonState?.running);
      const baseElapsed = Number(
        buttonState?.exactSeconds ?? buttonState?.elapsedSeconds ?? 0
      );
      const anchorTs = Number(buttonState?._receivedAt ?? tickNow);
      const liveElapsed = running
        ? Math.max(0, baseElapsed + Math.max(0, tickNow - anchorTs) / 1000)
        : baseElapsed;
      const timeStr = running ? formatDurationClock(liveElapsed) : liveValue ?? '00:00';
      const statusTxt = String(buttonState?.label ?? 'READY');
      return (
        <View style={styles.wCardWrap}>
          <View style={[styles.wCornerGlow, { backgroundColor: 'rgba(50, 173, 230, 0.2)' }]} pointerEvents="none" />
          <View style={styles.wTopRow}>
            <View style={styles.wTagRow}>
              <View style={[styles.wDot, { backgroundColor: running ? '#30D158' : '#32ADE6' }]} />
              <Text style={[styles.wTag, { color: '#32ADE6' }]}>{statusTxt}</Text>
            </View>
            <MaterialIcons name={running ? 'pause' : 'play-arrow'} size={15} color="#32ADE6" />
          </View>
          <Text style={[styles.wBigMono, { fontSize: isLargeSquare ? 38 : isWide ? 28 : 20 }]}>{timeStr}</Text>
          <Text style={styles.wSubHint} numberOfLines={1}>
            {running ? 'Tap to pause · Hold reset' : 'Tap to start · Hold reset'}
          </Text>
        </View>
      );
    }

    // 6. Interactive Tally Counter
    if (metric === 'counter') {
      const cnt = String(buttonState?.value ?? '0');
      return (
        <View style={styles.counterWrap}>
          <View style={[styles.wCornerGlow, { backgroundColor: 'rgba(255, 214, 10, 0.16)' }]} pointerEvents="none" />
          <View style={styles.wTopRow}>
            <Text style={[styles.wTag, { color: '#FFD60A' }]}>COUNT</Text>
            <View style={styles.counterPlusPill}>
              <Text style={styles.counterPlusTxt}>+1</Text>
            </View>
          </View>
          <Text style={[styles.counterVal, { fontSize: isLargeSquare ? 48 : sm ? 24 : 32 }]}>{cnt}</Text>
          <Text style={styles.wSubHint} numberOfLines={1}>
            Hold to reset
          </Text>
        </View>
      );
    }

    // 7. Network Throughput & LAN IP
    if (metric === 'network') {
      const down = String(buttonState?.down ?? '0 B/s');
      const up = String(buttonState?.up ?? '0 B/s');
      const ip = String(buttonState?.ip ?? '');
      return (
        <View style={styles.wCardWrap}>
          <View style={[styles.wCornerGlow, { backgroundColor: 'rgba(100, 210, 255, 0.18)' }]} pointerEvents="none" />
          <View style={styles.wTopRow}>
            <Text style={[styles.wTag, { color: '#64D2FF' }]}>NETWORK</Text>
            <Text style={styles.wSubHint}>{ip || 'LAN'}</Text>
          </View>
          <View style={styles.netGrid}>
            <View style={styles.netCol}>
              <Text style={[styles.netDir, { color: '#30D158' }]}>↓ DOWN</Text>
              <Text style={styles.netSpeed} numberOfLines={1}>
                {down}
              </Text>
            </View>
            <View style={styles.netCol}>
              <Text style={[styles.netDir, { color: '#64D2FF' }]}>↑ UP</Text>
              <Text style={styles.netSpeed} numberOfLines={1}>
                {up}
              </Text>
            </View>
          </View>
        </View>
      );
    }

    // 8. Disk Storage Card
    if (metric === 'storage') {
      const pct = Math.min(100, Math.max(0, Number(buttonState?.percent ?? 0)));
      const freeGb = buttonState?.freeGb ?? '--';
      const usedGb = buttonState?.usedGb ?? '--';
      const totalGb = buttonState?.totalGb ?? '--';
      return (
        <View style={styles.wCardWrap}>
          <View style={[styles.wCornerGlow, { backgroundColor: 'rgba(10, 132, 255, 0.2)' }]} pointerEvents="none" />
          <View style={styles.wTopRow}>
            <Text style={[styles.wTag, { color: '#60A5FA' }]}>STORAGE</Text>
            <Text style={[styles.vitalCardPct, { color: '#60A5FA', fontSize: 12 }]}>{pct}%</Text>
          </View>
          <View>
            <Text style={[styles.wBigValue, { fontSize: isLargeSquare ? 28 : 19 }]}>
              {String(freeGb)} GB <Text style={styles.wUnit}>free</Text>
            </Text>
            <Text style={styles.wSubHint}>
              {String(usedGb)} / {String(totalGb)} GB used
            </Text>
          </View>
          <View style={styles.vitalTrack}>
            <View style={[styles.vitalFill, { width: `${pct}%`, backgroundColor: '#0A84FF' }]} />
          </View>
        </View>
      );
    }

    // 9. Battery & Power Card
    if (metric === 'battery') {
      const pct = Math.min(100, Math.max(0, Number(buttonState?.percent ?? 100)));
      const charging = Boolean(buttonState?.charging);
      const val = String(buttonState?.value ?? `${pct}%`);
      const src = String(buttonState?.label ?? 'Power');
      const accent = pct <= 20 && !charging ? '#FF9F0A' : '#30D158';
      return (
        <View style={styles.wCardWrap}>
          <View style={[styles.wCornerGlow, { backgroundColor: hexToRgba(accent, 0.2) }]} pointerEvents="none" />
          <View style={styles.wTopRow}>
            <View style={styles.wTagRow}>
              <MaterialIcons name={charging ? 'bolt' : 'battery-full'} size={13} color={accent} />
              <Text style={[styles.wTag, { color: accent }]} numberOfLines={1}>
                {src.toUpperCase()}
              </Text>
            </View>
          </View>
          <Text style={[styles.wBigValue, { fontSize: isLargeSquare ? 34 : 23 }]}>{val}</Text>
          <View style={styles.vitalTrack}>
            <View style={[styles.vitalFill, { width: `${pct}%`, backgroundColor: accent }]} />
          </View>
        </View>
      );
    }

    // 10. System Uptime Card
    if (metric === 'uptime') {
      const upStr = String(buttonState?.uptime ?? liveValue ?? '--');
      const loadStr = String(buttonState?.load ?? '--');
      const osStr = String(buttonState?.os ?? 'SYS');
      const cores = String(buttonState?.cores ?? '');
      return (
        <View style={styles.wCardWrap}>
          <View style={[styles.wCornerGlow, { backgroundColor: 'rgba(191, 90, 242, 0.2)' }]} pointerEvents="none" />
          <View style={styles.wTopRow}>
            <Text style={[styles.wTag, { color: '#BF5AF2' }]}>UPTIME</Text>
            <Text style={styles.wSubHint}>{osStr}</Text>
          </View>
          <Text style={[styles.wBigValue, { fontSize: isLargeSquare ? 30 : 21 }]} numberOfLines={1}>
            {upStr}
          </Text>
          <Text style={styles.wSubHint} numberOfLines={1}>
            Load {loadStr}
            {cores ? ` · ${cores}c` : ''}
          </Text>
        </View>
      );
    }

    // 11. Control Center Audio HUD
    if (metric === 'audio_hud') {
      const vol = Math.min(100, Math.max(0, Number(buttonState?.volume ?? 50)));
      const muted = Boolean(buttonState?.muted);
      const micMuted = Boolean(buttonState?.micMuted);
      return (
        <View style={styles.wCardWrap}>
          <View style={[styles.wCornerGlow, { backgroundColor: 'rgba(255, 159, 10, 0.2)' }]} pointerEvents="none" />
          <View style={styles.wTopRow}>
            <View style={styles.wTagRow}>
              <MaterialIcons name={muted ? 'volume-off' : 'volume-up'} size={13} color="#FF9F0A" />
              <Text style={[styles.wTag, { color: '#FF9F0A' }]}>AUDIO</Text>
            </View>
            <View style={[styles.micBadge, { backgroundColor: micMuted ? 'rgba(255,69,58,0.18)' : 'rgba(48,209,88,0.18)' }]}>
              <Text style={[styles.micBadgeTxt, { color: micMuted ? '#FF453A' : '#30D158' }]}>
                {micMuted ? 'MIC OFF' : 'MIC ON'}
              </Text>
            </View>
          </View>
          <Text style={[styles.wBigValue, { fontSize: isLargeSquare ? 32 : 21 }]}>
            {muted ? 'MUTED' : `${vol}%`}
          </Text>
          <View style={styles.vitalTrack}>
            <View style={[styles.vitalFill, { width: `${muted ? 0 : vol}%`, backgroundColor: '#FF9F0A' }]} />
          </View>
        </View>
      );
    }

    // 12. Apple Weather Card
    if (metric === 'weather') {
      const temp = String(buttonState?.temp ?? liveValue ?? '--°');
      const city = String(buttonState?.city ?? buttonState?.label ?? 'Weather');
      const cond = String(buttonState?.condition ?? 'Updating');
      const kind = String(buttonState?.kind ?? 'wb_sunny');
      const high = String(buttonState?.high ?? '');
      const low = String(buttonState?.low ?? '');
      const wxIcon: MaterialIconName =
        kind === 'cloud' || kind === 'partly_cloudy'
          ? 'cloud'
          : kind === 'rain'
            ? 'grain'
            : kind === 'snow'
              ? 'ac-unit'
              : kind === 'storm'
                ? 'flash-on'
                : 'wb-sunny';
      const wxColor = wxIcon === 'wb-sunny' ? '#FFD60A' : '#7DD3FC';
      return (
        <View style={styles.wCardWrap}>
          <View style={[styles.wCornerGlow, { backgroundColor: 'rgba(56, 189, 248, 0.25)' }]} pointerEvents="none" />
          <View style={styles.wTopRow}>
            <Text style={styles.weatherCity} numberOfLines={1}>
              {city}
            </Text>
            <MaterialIcons name={wxIcon} size={18} color={wxColor} />
          </View>
          <View style={styles.weatherBottom}>
            <Text style={[styles.weatherTemp, { fontSize: isLargeSquare ? 40 : 25 }]}>{temp}</Text>
            <View style={{ alignItems: 'flex-end' }}>
              <Text style={styles.weatherCond} numberOfLines={1}>
                {cond}
              </Text>
              {high && low ? (
                <Text style={styles.wSubHint}>
                  H:{high} L:{low}
                </Text>
              ) : null}
            </View>
          </View>
        </View>
      );
    }

    // 13. Apple StandBy Clock widget (2x2 or wide)
    if (metric === 'clock' && (widgetStyle === 'apple_clock' || isLargeSquare || isWide)) {
      const timeStr = liveValue ?? '--:--';
      const dateStr = String(buttonState?.label ?? displayLabel);
      const weekday = String(buttonState?.weekday ?? '');
      return (
        <View style={[styles.appleClockWrap, isWide && !isLargeSquare && styles.appleClockWide]}>
          <View style={styles.appleClockGlow} pointerEvents="none" />
          <View style={{ flex: isWide && !isLargeSquare ? 1 : undefined }}>
            <View style={styles.appleClockHeader}>
              <View style={styles.appleClockDot} />
              <Text style={styles.appleClockTag}>LOCAL TIME</Text>
            </View>
            <Text
              style={[
                styles.appleClockTime,
                { fontSize: isLargeSquare ? 48 : Math.min(36, Math.round(height * 0.38)) },
              ]}
            >
              {timeStr}
            </Text>
          </View>
          <View style={styles.appleDatePill}>
            <Text style={styles.appleDateText} numberOfLines={1}>
              {weekday ? `${dateStr}` : dateStr}
            </Text>
          </View>
        </View>
      );
    }

    // 3. Apple Music / Now Playing widget
    if (metric === 'now_playing' && (widgetStyle === 'apple_music' || isWide || isLargeSquare)) {
      const playing = Boolean(buttonState?.playing);
      const track = String(buttonState?.track ?? (liveValue && liveValue !== 'Idle' ? liveValue : 'Nothing Playing'));
      const artist = String(buttonState?.artist ?? (playing ? 'Playing' : 'Tap to Play / Pause'));
      return (
        <View style={[styles.appleMusicWrap, isLargeSquare && styles.appleMusicSquare]}>
          <View style={styles.appleMusicGlow} pointerEvents="none" />
          <View style={styles.appleMusicTopRow}>
            <View style={[styles.appleAlbumArt, isLargeSquare && { width: 54, height: 54, borderRadius: 15 }]}>
              <MaterialIcons name={playing ? 'graphic-eq' : 'music-note'} size={isLargeSquare ? 28 : 21} color="#FFFFFF" />
            </View>
            <View style={styles.eqBars}>
              <View style={[styles.eqBar, { height: playing ? 12 : 6, opacity: playing ? 1 : 0.4 }]} />
              <View style={[styles.eqBar, { height: playing ? 18 : 9, opacity: playing ? 1 : 0.4 }]} />
              <View style={[styles.eqBar, { height: playing ? 9 : 5, opacity: playing ? 1 : 0.4 }]} />
            </View>
          </View>
          <View style={{ flex: 1, minWidth: 0, justifyContent: 'center' }}>
            <Text style={styles.appleMusicBadge}>
              {playing ? String(buttonState?.app ?? 'NOW PLAYING').toUpperCase() : 'MEDIA'}
            </Text>
            <Text style={styles.appleMusicTrack} numberOfLines={1}>
              {track}
            </Text>
            <Text style={styles.appleMusicArtist} numberOfLines={1}>
              {artist}
            </Text>
          </View>
        </View>
      );
    }

    // 4. Apple Battery/Fitness inspired System Vitals widget
    if (metric === 'system_vitals') {
      const cpu = Math.min(100, Math.max(0, Number(buttonState?.cpu ?? 0)));
      const ram = Math.min(100, Math.max(0, Number(buttonState?.ram ?? 0)));
      const disk = Math.min(100, Math.max(0, Number(buttonState?.disk ?? 0)));
      const cards = [
        { label: 'CPU', pct: cpu, color: '#30D158', bg: 'rgba(48, 209, 88, 0.12)' },
        { label: 'RAM', pct: ram, color: '#FFD60A', bg: 'rgba(255, 214, 10, 0.12)' },
        { label: 'DISK', pct: disk, color: '#0A84FF', bg: 'rgba(10, 132, 255, 0.12)' },
      ];
      if (isWide || isLargeSquare) {
        return (
          <View style={[styles.vitalsCardsWrap, isLargeSquare && { flexDirection: 'column' }]}>
            {cards.map((c) => (
              <View
                key={c.label}
                style={[styles.vitalMiniCard, { backgroundColor: c.bg, borderColor: hexToRgba(c.color, 0.25) }]}
              >
                <View style={styles.vitalCardTop}>
                  <Text style={styles.vitalCardLbl}>{c.label}</Text>
                  <Text style={[styles.vitalCardPct, { color: c.color }]}>{c.pct}%</Text>
                </View>
                <View style={styles.vitalTrack}>
                  <View style={[styles.vitalFill, { width: `${c.pct}%`, backgroundColor: c.color }]} />
                </View>
              </View>
            ))}
          </View>
        );
      }
      return (
        <View style={styles.vitalsWrap}>
          {cards.map((bar) => (
            <View key={bar.label} style={styles.vitalRow}>
              <Text style={styles.vitalName}>{bar.label}</Text>
              <View style={styles.vitalTrack}>
                <View style={[styles.vitalFill, { width: `${bar.pct}%`, backgroundColor: bar.color }]} />
              </View>
              <Text style={[styles.vitalVal, { color: bar.color }]}>{bar.pct}%</Text>
            </View>
          ))}
        </View>
      );
    }

    // Standard compact live_info button with subtle Apple gauge bar for cpu/ram
    const pctVal = Number(buttonState?.percent ?? NaN);
    const showGauge = (metric === 'cpu' || metric === 'ram') && Number.isFinite(pctVal);
    return (
      <View style={styles.compactLiveWrap}>
        <Text
          style={[
            styles.liveValue,
            {
              color: liveMetricColor(metric),
              fontSize: sm ? 17 : Math.min(26, Math.round(minDim * 0.28)),
            },
          ]}
          numberOfLines={2}
        >
          {liveValue ?? '--'}
        </Text>
        {showGauge ? (
          <View style={styles.compactGaugeTrack}>
            <View
              style={[
                styles.compactGaugeFill,
                {
                  width: `${Math.min(100, Math.max(0, pctVal))}%`,
                  backgroundColor: liveMetricColor(metric),
                },
              ]}
            />
          </View>
        ) : null}
        <Text style={[styles.label, { color: theme.colors.muted, fontSize: sm ? 10 : 11 }]} numberOfLines={1}>
          {displayLabel}
        </Text>
      </View>
    );
  };

  if (isVolumeSlider) {
    const pct = sliderLevel;
    const muted = pct === 0 || Boolean(buttonState?.muted);
    const spkIcon: MaterialIconName = muted ? 'volume-off' : pct < 45 ? 'volume-down' : 'volume-up';
    const accent = '#FF9F0A';
    return (
      <Animated.View
        style={{
          transform: [{ scale: scaleAnim }, { translateX: shakeAnim }],
        }}
      >
        <View
          accessibilityLabel={`${displayLabel} ${pct}%`}
          style={[
            styles.button,
            styles.volumeSliderTile,
            {
              width,
              height,
              borderRadius: cornerRadius,
              backgroundColor: '#131620',
              opacity: disabled ? 0.52 : 1,
              borderColor: isFlashingError
                ? theme.colors.danger
                : isFlashingSuccess
                  ? theme.colors.success
                  : 'rgba(255, 159, 10, 0.28)',
              borderTopColor: isFlashingError
                ? theme.colors.danger
                : 'rgba(255,255,255,0.18)',
            },
          ]}
          {...sliderPanResponder.panHandlers}
        >
          <View
            pointerEvents="none"
            style={
              isVerticalSlider
                ? [
                    styles.sliderFillVertical,
                    { height: `${pct}%`, backgroundColor: hexToRgba(accent, 0.28), borderTopColor: accent },
                  ]
                : [
                    styles.sliderFillHorizontal,
                    { width: `${pct}%`, backgroundColor: hexToRgba(accent, 0.28), borderRightColor: accent },
                  ]
            }
          />
          {isVerticalSlider ? (
            <View pointerEvents="none" style={styles.sliderOverlayVertical}>
              <Text style={styles.sliderPercent}>{pct}%</Text>
              <View style={styles.sliderIconPill}>
                <MaterialIcons name={spkIcon} size={22} color="#FFFFFF" />
              </View>
            </View>
          ) : sm && !isWide ? (
            <View pointerEvents="none" style={styles.sliderOverlayCompact}>
              <MaterialIcons name={spkIcon} size={20} color={accent} />
              <Text style={styles.sliderPercentCompact}>{pct}%</Text>
            </View>
          ) : (
            <View pointerEvents="none" style={styles.sliderOverlayHorizontal}>
              <View style={styles.sliderLeftRow}>
                <MaterialIcons name={spkIcon} size={20} color={accent} />
                <Text style={styles.sliderLabel} numberOfLines={1}>
                  {displayLabel}
                </Text>
              </View>
              <Text style={styles.sliderPercent}>{pct}%</Text>
            </View>
          )}
        </View>
      </Animated.View>
    );
  }

  return (
    <Animated.View
      style={{
        transform: [{ scale: scaleAnim }, { translateX: shakeAnim }],
      }}
    >
      <Pressable
        disabled={disabled}
        accessibilityLabel={displayLabel}
        onPressIn={() => animatePress(0.92)}
        onPressOut={() => animatePress(1)}
        onPress={() => onPress(button)}
        onLongPress={() => {
          const isInteractiveLive =
            isLiveInfo && ['pomodoro', 'stopwatch', 'counter', 'audio_hud'].includes(metric);
          if (button.longPressAction || isInteractiveLive) {
            onLongPress(button);
          }
        }}
        style={[
          styles.button,
          isAppTile && resolvedImageUri ? styles.appLogoOnlyButton : null,
          isWide && !isAppTile && !isLiveInfo ? styles.widePillButton : null,
          {
            width,
            height,
            borderRadius: cornerRadius,
            backgroundColor: cardFill,
            opacity: disabled ? 0.52 : 1,
            borderColor: isFlashingError
              ? theme.colors.danger
              : isFlashingSuccess
                ? theme.colors.success
                : isToggle && toggleActive
                  ? hexToRgba(displayColors.text, 0.5)
                  : 'rgba(255,255,255,0.09)',
            borderTopColor: isFlashingError
              ? theme.colors.danger
              : isFlashingSuccess
                ? theme.colors.success
                : 'rgba(255,255,255,0.18)',
          },
        ]}
      >
        {isLiveInfo ? (
          renderAppleWidget()
        ) : resolvedImageUri && isAppTile ? (
          <Image
            source={{ uri: resolvedImageUri }}
            style={[styles.fullAppImage, { borderRadius: cornerRadius, opacity: appIconOpacity }]}
            fadeDuration={0}
            resizeMode="cover"
            onError={() => setImageFailed(true)}
          />
        ) : resolvedImageUri ? (
          <>
            <View style={[styles.appIconFrame, isWide && { marginBottom: 0 }]}>
              <Image
                source={{ uri: resolvedImageUri }}
                style={{
                  width: appIconSize,
                  height: appIconSize,
                  borderRadius: Math.round(appIconSize * 0.26),
                }}
                fadeDuration={0}
                resizeMode="cover"
                onError={() => setImageFailed(true)}
              />
            </View>
            {!isAppTile ? (
              <Text
                style={[styles.label, { color: '#E5E7EB', fontSize: sm ? 10 : 11.5 }]}
                numberOfLines={1}
              >
                {displayLabel}
              </Text>
            ) : null}
          </>
        ) : isWide && !isAppTile ? (
          <View style={styles.wideInner}>
            <View
              style={[
                styles.iconHalo,
                {
                  marginBottom: 0,
                  width: Math.round(minDim * 0.5),
                  height: Math.round(minDim * 0.5),
                  borderRadius: Math.round(minDim * 0.18),
                  backgroundColor: haloColor,
                },
              ]}
            >
              {displayIcon.kind === 'emoji' ? (
                <Text style={[styles.emoji, { fontSize: iconGlyphSize }]}>{displayIcon.value}</Text>
              ) : (
                <MaterialIcons
                  name={resolveMaterialIcon(displayIcon.value)}
                  size={iconGlyphSize}
                  color={iconTint}
                />
              )}
            </View>
            <View style={{ flex: 1, minWidth: 0 }}>
              <Text style={styles.wideLabel} numberOfLines={1}>
                {displayLabel}
              </Text>
              {isToggle ? (
                <Text style={[styles.wideSub, { color: toggleActive ? displayColors.text : theme.colors.muted }]}>
                  {toggleActive ? 'ON' : 'OFF'}
                </Text>
              ) : null}
            </View>
          </View>
        ) : (
          <>
            <View
              style={[
                styles.iconHalo,
                isAppTile ? { marginBottom: 0, opacity: appIconOpacity } : null,
                {
                  width: haloSize,
                  height: haloSize,
                  borderRadius: Math.round(haloSize * 0.36),
                  backgroundColor: haloColor,
                },
              ]}
            >
              {displayIcon.kind === 'emoji' ? (
                <Text style={[styles.emoji, { fontSize: iconGlyphSize }]}>{displayIcon.value}</Text>
              ) : (
                <MaterialIcons
                  name={resolveMaterialIcon(displayIcon.value)}
                  size={iconGlyphSize}
                  color={iconTint}
                />
              )}
            </View>
            {!isAppTile ? (
              <Text
                style={[
                  styles.label,
                  {
                    color: '#E5E7EB',
                    fontSize: sm ? 10 : 11.5,
                  },
                ]}
                numberOfLines={1}
              >
                {displayLabel}
              </Text>
            ) : null}
          </>
        )}

        {isToggle ? (
          <View
            style={[
              styles.toggleIndicator,
              {
                backgroundColor: toggleActive ? displayColors.text : 'rgba(255,255,255,0.18)',
              },
            ]}
          />
        ) : isFolder ? (
          <View style={styles.cornerBadge}>
            <MaterialIcons name="chevron-right" size={14} color="rgba(255,255,255,0.45)" />
          </View>
        ) : hasLongPress ? (
          <View style={[styles.cornerBadge, { zIndex: 2 }]}>
            <Text style={styles.longPressDots}>•••</Text>
          </View>
        ) : null}
      </Pressable>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  emptySlot: {
    backgroundColor: 'rgba(255, 255, 255, 0.02)',
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.04)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  button: {
    borderWidth: 1,
    borderTopWidth: 1.5,
    borderBottomWidth: 2.5,
    borderBottomColor: 'rgba(0, 0, 0, 0.55)',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 8,
    paddingVertical: 8,
    shadowColor: '#000',
    shadowOpacity: 0.55,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 6 },
    elevation: 6,
    overflow: 'hidden',
  },
  widePillButton: {
    paddingHorizontal: 14,
    alignItems: 'stretch',
  },
  wideInner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  wideLabel: {
    color: '#F3F4F6',
    fontSize: 13.5,
    fontWeight: '700',
  },
  wideSub: {
    fontSize: 10.5,
    fontWeight: '700',
    marginTop: 2,
    letterSpacing: 0.4,
  },
  appIconFrame: {
    marginBottom: 6,
    shadowColor: '#000',
    shadowOpacity: 0.5,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 4 },
  },
  appLogoOnlyButton: {
    paddingHorizontal: 0,
    paddingVertical: 0,
    overflow: 'hidden',
  },
  fullAppImage: {
    width: '100%',
    height: '100%',
  },
  iconHalo: {
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 6,
  },
  toggleIndicator: {
    position: 'absolute',
    top: 9,
    right: 9,
    width: 7,
    height: 7,
    borderRadius: 999,
  },
  cornerBadge: {
    position: 'absolute',
    top: 7,
    right: 7,
  },
  longPressDots: {
    color: 'rgba(255,255,255,0.4)',
    fontSize: 9,
    letterSpacing: 1,
  },
  liveValue: {
    fontWeight: '700',
    textAlign: 'center',
    marginBottom: 4,
    letterSpacing: -0.6,
  },
  emoji: {
    textAlign: 'center',
  },
  label: {
    fontWeight: '600',
    textAlign: 'center',
    letterSpacing: 0.1,
  },
  // Apple-style Widgets
  appleCalWrap: {
    width: '100%',
    height: '100%',
    justifyContent: 'space-between',
    paddingHorizontal: 6,
    paddingVertical: 4,
  },
  appleCalGlow: {
    position: 'absolute',
    top: -28,
    right: -28,
    width: 72,
    height: 72,
    borderRadius: 999,
    backgroundColor: 'rgba(255, 69, 58, 0.14)',
  },
  appleCalTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  appleCalWeekday: {
    color: '#FF453A',
    fontSize: 10.5,
    fontWeight: '800',
    letterSpacing: 0.9,
  },
  appleCalMonthTop: {
    color: 'rgba(255,255,255,0.45)',
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 0.6,
  },
  appleCalBody: {
    flex: 1,
    alignItems: 'flex-start',
    justifyContent: 'center',
  },
  appleCalDay: {
    color: '#F9FAFB',
    fontWeight: '800',
    letterSpacing: -1.6,
  },
  appleClockWrap: {
    width: '100%',
    height: '100%',
    padding: 6,
    justifyContent: 'space-between',
    alignItems: 'flex-start',
  },
  appleClockGlow: {
    position: 'absolute',
    top: -40,
    right: -40,
    width: 110,
    height: 110,
    borderRadius: 999,
    backgroundColor: 'rgba(10, 132, 255, 0.18)',
  },
  appleClockWide: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 8,
  },
  appleClockHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    marginBottom: 2,
  },
  appleClockDot: {
    width: 5,
    height: 5,
    borderRadius: 999,
    backgroundColor: '#0A84FF',
  },
  appleClockTag: {
    color: '#9CA3AF',
    fontSize: 9.5,
    fontWeight: '700',
    letterSpacing: 0.9,
  },
  appleClockTime: {
    color: '#FFFFFF',
    fontWeight: '700',
    letterSpacing: -1.6,
    fontVariant: ['tabular-nums'],
  },
  appleDatePill: {
    backgroundColor: 'rgba(255, 255, 255, 0.08)',
    borderRadius: 999,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.1)',
  },
  appleDateText: {
    color: '#F3F4F6',
    fontSize: 11,
    fontWeight: '700',
  },
  appleMusicWrap: {
    width: '100%',
    height: '100%',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    paddingHorizontal: 6,
  },
  appleMusicGlow: {
    position: 'absolute',
    top: -36,
    left: -36,
    width: 120,
    height: 120,
    borderRadius: 999,
    backgroundColor: 'rgba(255, 55, 95, 0.2)',
  },
  appleMusicTopRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  appleMusicSquare: {
    flexDirection: 'column',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    padding: 6,
  },
  appleAlbumArt: {
    width: 42,
    height: 42,
    borderRadius: 12,
    backgroundColor: '#FF2D55',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.22)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  eqBars: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    gap: 2.5,
    height: 18,
  },
  eqBar: {
    width: 3,
    borderRadius: 999,
    backgroundColor: '#FF375F',
  },
  appleMusicBadge: {
    color: '#FF6482',
    fontSize: 9.5,
    fontWeight: '800',
    letterSpacing: 0.7,
    marginBottom: 2,
  },
  appleMusicTrack: {
    color: '#FFFFFF',
    fontSize: 13.5,
    fontWeight: '700',
  },
  appleMusicArtist: {
    color: 'rgba(255,255,255,0.62)',
    fontSize: 11.5,
    fontWeight: '500',
    marginTop: 1,
  },
  vitalsCardsWrap: {
    width: '100%',
    height: '100%',
    flexDirection: 'row',
    gap: 6,
    padding: 2,
  },
  vitalMiniCard: {
    flex: 1,
    borderRadius: 12,
    borderWidth: 1,
    paddingHorizontal: 8,
    paddingVertical: 7,
    justifyContent: 'space-between',
  },
  vitalCardTop: {
    flexDirection: 'row',
    alignItems: 'baseline',
    justifyContent: 'space-between',
    gap: 4,
  },
  vitalCardLbl: {
    color: '#D1D5DB',
    fontSize: 9.5,
    fontWeight: '700',
    letterSpacing: 0.6,
  },
  vitalCardPct: {
    fontSize: 14,
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
  },
  vitalsWrap: {
    width: '100%',
    height: '100%',
    justifyContent: 'center',
    paddingHorizontal: 6,
    gap: 6,
  },
  vitalRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  vitalName: {
    color: '#D1D5DB',
    fontSize: 10,
    fontWeight: '700',
    width: 30,
  },
  vitalTrack: {
    flex: 1,
    height: 7,
    borderRadius: 999,
    backgroundColor: 'rgba(255,255,255,0.1)',
    overflow: 'hidden',
  },
  vitalFill: {
    height: '100%',
    borderRadius: 999,
  },
  vitalVal: {
    fontSize: 10.5,
    fontWeight: '700',
    width: 30,
    textAlign: 'right',
  },
  compactLiveWrap: {
    width: '100%',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 4,
  },
  compactGaugeTrack: {
    width: '72%',
    height: 4,
    borderRadius: 999,
    backgroundColor: 'rgba(255,255,255,0.1)',
    overflow: 'hidden',
  },
  compactGaugeFill: {
    height: '100%',
    borderRadius: 999,
  },
  // Extended Apple Widget Gallery styles
  calWeekStrip: {
    flexDirection: 'row',
    width: '100%',
    justifyContent: 'space-between',
    paddingTop: 5,
    borderTopWidth: 1,
    borderTopColor: 'rgba(255,255,255,0.08)',
  },
  calWeekCell: {
    width: 18,
    height: 18,
    borderRadius: 999,
    alignItems: 'center',
    justifyContent: 'center',
  },
  calWeekToday: {
    backgroundColor: '#FF453A',
  },
  calWeekDow: {
    fontSize: 9.5,
    fontWeight: '700',
    color: 'rgba(255,255,255,0.52)',
  },
  flipClockWrap: {
    width: '100%',
    height: '100%',
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    padding: 3,
  },
  flipCard: {
    flex: 1,
    height: '88%',
    borderRadius: 12,
    backgroundColor: '#1D222F',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.09)',
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
  },
  flipDigit: {
    color: '#F9FAFB',
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
    letterSpacing: -1,
  },
  flipHinge: {
    position: 'absolute',
    left: 0,
    right: 0,
    top: '50%',
    height: 1.5,
    backgroundColor: 'rgba(0,0,0,0.48)',
  },
  worldWrap: {
    width: '100%',
    height: '100%',
    flexDirection: 'row',
    gap: 6,
    padding: 2,
  },
  worldGlow: {
    position: 'absolute',
    top: -36,
    right: -36,
    width: 100,
    height: 100,
    borderRadius: 999,
    backgroundColor: 'rgba(94, 92, 230, 0.22)',
  },
  worldCityCard: {
    flex: 1,
    borderRadius: 12,
    backgroundColor: 'rgba(255,255,255,0.05)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.08)',
    paddingHorizontal: 8,
    paddingVertical: 6,
    justifyContent: 'space-between',
  },
  worldCityTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  worldCityLbl: {
    color: '#A5B4FC',
    fontSize: 9.5,
    fontWeight: '800',
    letterSpacing: 0.7,
  },
  worldTime: {
    color: '#FFFFFF',
    fontWeight: '700',
    fontVariant: ['tabular-nums'],
    letterSpacing: -0.5,
  },
  worldShift: {
    color: 'rgba(255,255,255,0.45)',
    fontSize: 9,
    fontWeight: '600',
  },
  wCardWrap: {
    width: '100%',
    height: '100%',
    padding: 5,
    justifyContent: 'space-between',
  },
  wCornerGlow: {
    position: 'absolute',
    top: -32,
    right: -32,
    width: 96,
    height: 96,
    borderRadius: 999,
  },
  wTopRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 4,
    width: '100%',
  },
  wTagRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    flex: 1,
  },
  wDot: {
    width: 6,
    height: 6,
    borderRadius: 999,
  },
  wTag: {
    fontSize: 9.5,
    fontWeight: '800',
    letterSpacing: 0.8,
  },
  wBigMono: {
    color: '#FFFFFF',
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
    letterSpacing: -1,
  },
  wBigValue: {
    color: '#FFFFFF',
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
    letterSpacing: -0.6,
  },
  wUnit: {
    fontSize: 11,
    fontWeight: '600',
    color: 'rgba(255,255,255,0.55)',
  },
  wSubHint: {
    color: 'rgba(255,255,255,0.55)',
    fontSize: 9.5,
    fontWeight: '600',
  },
  counterWrap: {
    width: '100%',
    height: '100%',
    padding: 5,
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  counterPlusPill: {
    paddingHorizontal: 5,
    paddingVertical: 1.5,
    borderRadius: 999,
    backgroundColor: 'rgba(255, 214, 10, 0.16)',
  },
  counterPlusTxt: {
    color: '#FFD60A',
    fontSize: 9,
    fontWeight: '800',
  },
  counterVal: {
    color: '#FFFFFF',
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
  },
  netGrid: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    justifyContent: 'space-between',
    gap: 8,
  },
  netCol: {
    flex: 1,
  },
  netDir: {
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 0.5,
    marginBottom: 2,
  },
  netSpeed: {
    color: '#FFFFFF',
    fontSize: 14,
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
  },
  micBadge: {
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: 999,
  },
  micBadgeTxt: {
    fontSize: 8.5,
    fontWeight: '800',
    letterSpacing: 0.5,
  },
  weatherCity: {
    color: '#BAE6FD',
    fontSize: 11,
    fontWeight: '700',
    flex: 1,
  },
  weatherBottom: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    justifyContent: 'space-between',
  },
  weatherTemp: {
    color: '#FFFFFF',
    fontWeight: '700',
    fontVariant: ['tabular-nums'],
    letterSpacing: -1.2,
  },
  weatherCond: {
    color: 'rgba(255,255,255,0.85)',
    fontSize: 10.5,
    fontWeight: '600',
  },
  volumeSliderTile: {
    paddingHorizontal: 0,
    paddingVertical: 0,
    alignItems: 'stretch',
    justifyContent: 'center',
  },
  sliderFillHorizontal: {
    position: 'absolute',
    left: 0,
    top: 0,
    bottom: 0,
    borderRightWidth: 2.5,
  },
  sliderFillVertical: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    borderTopWidth: 2.5,
  },
  sliderOverlayHorizontal: {
    width: '100%',
    height: '100%',
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 14,
  },
  sliderLeftRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    flex: 1,
    minWidth: 0,
  },
  sliderOverlayVertical: {
    width: '100%',
    height: '100%',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 12,
  },
  sliderOverlayCompact: {
    width: '100%',
    height: '100%',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 3,
  },
  sliderIconPill: {
    width: 34,
    height: 34,
    borderRadius: 12,
    backgroundColor: 'rgba(255,255,255,0.08)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  sliderLabel: {
    color: '#F3F4F6',
    fontSize: 13,
    fontWeight: '700',
  },
  sliderPercent: {
    color: '#FFFFFF',
    fontSize: 13.5,
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
  },
  sliderPercentCompact: {
    color: '#FFFFFF',
    fontSize: 11.5,
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
  },
});
