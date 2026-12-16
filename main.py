import pygame
import time
import datetime
import math
import shutil
import subprocess
from pathlib import Path

def parse_future_datetime(target_time_str, option, now):
    try:
        target_time = datetime.datetime.strptime(target_time_str, "%H:%M").time()
    except ValueError:
        raise ValueError(f"{option} は 00:00～23:59 で指定してください（入力値 {target_time_str!r}）") from None
    target = datetime.datetime.combine(now.date(), target_time)
    if target <= now:
        target += datetime.timedelta(days=1)
    return target

def wait_until(target_datetime):
    while (remaining := (target_datetime - datetime.datetime.now()).total_seconds()) > 0:
        time.sleep(min(10, remaining))

def fade_schedule(start, stop, sleep_volume_ratio, fade_out_delay, fade_in_before, fade_duration):
    if not 0 <= sleep_volume_ratio <= 1:
        raise ValueError("--sleep_volume_ratio は 0～1 で指定してください")
    if not 0 <= fade_out_delay < math.inf:
        raise ValueError("--fade_out_delay は 0 分以上で指定してください")
    if not 0 < fade_in_before < math.inf:
        raise ValueError("--fade_in_before は 0 分より大きくしてください")
    if not 0 < fade_duration <= fade_in_before * 60 or not math.isfinite(fade_duration):
        raise ValueError("--fade_duration は正の秒数で、停止までに復帰が完了する長さにしてください")

    available = (stop - start).total_seconds()
    if sleep_volume_ratio == 1 or available < (fade_out_delay + fade_in_before) * 60 + fade_duration:
        return None
    return (start + datetime.timedelta(minutes=fade_out_delay),
            stop - datetime.timedelta(minutes=fade_in_before))

def fade_volume(sound, start, duration, initial, final):
    wait_until(start)
    while True:
        elapsed = (datetime.datetime.now() - start).total_seconds()
        if elapsed >= duration:
            sound.set_volume(final)
            return
        progress = max(0, elapsed / duration)
        weight = (1 - math.cos(math.pi * progress)) / 2
        sound.set_volume(initial + (final - initial) * weight)
        time.sleep(min(0.1, duration - elapsed))

def load_sound(path):
    if Path(path).suffix.lower() != ".m4a":
        return pygame.mixer.Sound(file=path)

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ValueError("M4A の読み込みには FFmpeg が必要です。PATH を確認してください")

    # pygame のミキサーに合わせて、ヘッダーなしの PCM に変換する。
    rate, sample_format, channels = pygame.mixer.get_init()
    if sample_format != -16:
        raise ValueError("M4A の再生には符号付き 16 ビットのミキサーが必要です")
    result = subprocess.run(
        [ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", str(Path(path).absolute()),
         "-map", "0:a:0", "-ar", str(rate), "-ac", str(channels), "-f", "s16le", "pipe:1"],
        capture_output=True,
    )
    if result.returncode or not result.stdout:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(detail or "FFmpeg で音声を取得できませんでした")
    return pygame.mixer.Sound(buffer=result.stdout)

def prepare_sounds(paths, volumes):
    errors = []
    for i, (path, volume) in enumerate(zip(paths, volumes), 1):
        if not 0 <= volume <= 1:
            errors.append(f"--volume{i} は 0～1 で指定してください（入力値 {volume}）")
        if not path and i == 1:
            errors.append("--sound1_path は必須です")
        elif path and not Path(path).is_file():
            errors.append(f"--sound{i}_path ファイルが見つかりません：{Path(path).absolute()}")
    if errors:
        raise ValueError("\n".join(errors))

    try:
        pygame.mixer.init()
    except pygame.error as exc:
        raise ValueError(f"音声出力を初期化できません：{exc}") from exc

    sounds = []
    for i, (path, volume) in enumerate(zip(paths, volumes), 1):
        if not path:
            sounds.append(None)
            continue
        try:
            sound = load_sound(path)
            if sound.get_length() <= 0:
                raise ValueError("再生時間がゼロです")
            sound.set_volume(volume)
        except (pygame.error, OSError, ValueError) as exc:
            raise ValueError(f"--sound{i}_path 音声を読み込めません：{path}（{exc}）") from exc
        sounds.append(sound)
    return sounds

def play_loop(path, sound):
    if sound.play(loops=-1) is None:
        raise pygame.error(f"再生できません：{path}")
    print(f"[{datetime.datetime.now().time()}] 再生開始：{path}")

def stop_all():
    pygame.mixer.stop()
    print(f"[{datetime.datetime.now().time()}] 再生停止")

def play_once(path, sound):
    if sound is None:
        return
    if sound.play() is None:
        raise pygame.error(f"再生できません：{path}")
    print(f"[{datetime.datetime.now().time()}] アラーム開始：{path}")
    time.sleep(sound.get_length())

def main(
    volume1,
    volume2,
    volume3,
    sound1_path,
    sound2_path,
    sound3_path,
    time1,
    time2,
    check=False,
    sleep_volume_ratio=0.5,
    fade_out_delay=90,
    fade_in_before=90,
    fade_duration=60,
):
    now = datetime.datetime.now()
    dt1 = parse_future_datetime(time1, "--time1", now)
    dt2 = parse_future_datetime(time2, "--time2", now)
    if dt2 < dt1:
        raise ValueError(f"--time2（{dt2}）が --time1（{dt1}）より前です。設定時刻を確認してください")
    schedule = fade_schedule(now, dt1, sleep_volume_ratio, fade_out_delay, fade_in_before, fade_duration)
    sleep_volume = volume1 * sleep_volume_ratio
    sound1, sound2, sound3 = prepare_sounds(
        (sound1_path, sound2_path, sound3_path), (volume1, volume2, volume3)
    )

    print(f"現在時刻：{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"sound1 will stop ：{dt1}")
    print(f"sound2 will start：{dt2}")
    if schedule:
        fade_out, fade_in = schedule
        print(f"減音開始：{fade_out:%Y-%m-%d %H:%M:%S}　復帰開始：{fade_in:%Y-%m-%d %H:%M:%S}")
        print(f"ノイズ音量：{volume1:g} → {sleep_volume:g} → {volume1:g}（各 {fade_duration:g} 秒）")
    else:
        print(f"ノイズ音量：{volume1:g} で一定（倍率が 1 または再生時間が短いため）")

    if check:
        print("起動チェック完了")
        return

    play_loop(sound1_path, sound1)
    if schedule:
        fade_volume(sound1, fade_out, fade_duration, volume1, sleep_volume)
        fade_volume(sound1, fade_in, fade_duration, sleep_volume, volume1)
    wait_until(dt1)
    stop_all()

    wait_until(dt2)
    play_once(sound2_path, sound2)

    time.sleep(30)
    play_once(sound3_path, sound3)

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="you can sleep perfectly")

    parser.add_argument("--volume1", type=float, default=0.4)
    parser.add_argument("--volume2", type=float, default=0.7)
    parser.add_argument("--volume3", type=float, default=1.0)
    parser.add_argument("--sleep_volume_ratio", type=float, default=0.5, help="睡眠中の音量倍率（既定 0.5、1 で一定）")
    parser.add_argument("--fade_out_delay", type=float, default=90, help="起動から減音開始までの分数（既定 90）")
    parser.add_argument("--fade_in_before", type=float, default=90, help="停止の何分前から音量を戻すか（既定 90）")
    parser.add_argument("--fade_duration", type=float, default=60, help="各フェードの秒数（既定 60）")

    parser.add_argument("--sound1_path", type=str, default="sound/pink_noise_cutoff_0.005.wav" )
    parser.add_argument("--sound2_path", type=str, default="sound/1-04 海馬成長痛.mp3" )
    parser.add_argument("--sound3_path", type=str, default="sound/kiki.wav" )

    parser.add_argument("--time1", type=str, default="07:00" )
    parser.add_argument("--time2", type=str, default="07:05" )

    parser.add_argument("--check", action="store_true", help="起動チェックだけ行い、再生せずに終了")
    args = parser.parse_args()
    try:
        main(**vars(args))
    except (ValueError, OSError, pygame.error) as exc:
        parser.exit(1, f"エラー：{exc}\n")
