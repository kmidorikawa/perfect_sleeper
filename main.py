import pygame
import time
import datetime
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
    time.sleep(2)
    while datetime.datetime.now() < target_datetime:
        time.sleep(10)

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
            sound = pygame.mixer.Sound(file=path)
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
):
    now = datetime.datetime.now()
    dt1 = parse_future_datetime(time1, "--time1", now)
    dt2 = parse_future_datetime(time2, "--time2", now)
    if dt2 < dt1:
        raise ValueError(f"--time2（{dt2}）が --time1（{dt1}）より前です。設定時刻を確認してください")
    sound1, sound2, sound3 = prepare_sounds(
        (sound1_path, sound2_path, sound3_path), (volume1, volume2, volume3)
    )

    print(f"現在時刻：{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"sound1 will stop ：{dt1}")
    print(f"sound2 will start：{dt2}")

    if check:
        print("起動チェック完了")
        return

    play_loop(sound1_path, sound1)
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
