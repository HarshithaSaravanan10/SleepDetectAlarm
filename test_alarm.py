import time
from alarm import AlarmSystem

a = AlarmSystem()
print('[TEST] initial', a.is_playing, a.alarm_active)
a.play(loop=False)
# give time for alarm thread to start and finish
time.sleep(2)
print('[TEST] after play', a.is_playing, a.alarm_active)
a.stop()
time.sleep(0.5)
print('[TEST] after stop', a.is_playing, a.alarm_active)
