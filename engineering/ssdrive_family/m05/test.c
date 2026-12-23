#include <assert.h>
#include "supervisor.h"
int main(void) {
    Supervisor s={0};
    const int ok=LINK_OK|SCAN_OK|CHAIN_OK|RACK|STATION|REST|ALL_DRIVES;
    for (int bit=1;bit<=ALL_DRIVES;bit*=2){
        assert(!m_step(&s,RAISE,ok^bit,10,440000,0,0,0));
        assert(s.fault && !s.lift && !m_step(&s,RAISE,ok,10,440000,0,0,0));
        assert(!m_reset(&s,ok,10,52500));
        assert(m_reset(&s,ok,10,0));
    }
    assert(!m_step(&s,RAISE,ok,5,520000,0,0,0));
    assert(m_reset(&s,ok,5,0));
    assert(m_step(&s,RAISE,ok,10,500000,0,0,0) && s.lift==1);
    assert(!m_step(&s,CARRY,ok,10,500000,49000,500,0));
    assert(m_reset(&s,ok,0,0));
    assert(m_step(&s,RAISE,ok,0,500000,0,0,0));
    assert(m_step(&s,CARRY,ok,10,500000,52500,500,500));
    assert(s.wheel_mm_s[1]==297 && s.wheel_mm_s[0]==203);
    assert(s.wheel_mm_s[2]==s.wheel_mm_s[0] && s.wheel_mm_s[3]==s.wheel_mm_s[1]);
    assert(m_step(&s,CARRY,ok,10,500000,52500,450,180));
    assert(s.wheel_mm_s[1]==269 && s.wheel_mm_s[0]==231);
    assert(m_step(&s,CARRY,ok,10,500000,52500,-450,-180));
    assert(s.wheel_mm_s[1]==-269 && s.wheel_mm_s[0]==-231);
    assert(m_step(&s,CARRY,ok,10,500000,52500,500,0));
    assert(s.wheel_mm_s[1]==500 && s.wheel_mm_s[0]==500);
    assert(!m_step(&s,CARRY,ok,251,500000,52500,500,0));
    assert(!s.wheel_mm_s[1] && !s.lift);
    assert(m_reset(&s,ok,0,0));
    assert(m_step(&s,RAISE,ok,0,440000,0,0,0));
    assert(m_step(&s,CARRY,ok,0,440000,52000,0,0));
    assert(!m_step(&s,LOWER,ok^REST,0,440000,52000,0,0));
    for (int sign = -1; sign <= 1; sign += 2) {
        assert(m_reset(&s, ok, 0, 0));
        assert(m_step(&s, RAISE, ok, 250, 40000, 0, 0, 0));
        assert(m_step(&s, RAISE, ok, 250, 40000, 55000, 0, 0));
        assert(s.lift == 0);
        for (int v = 0; v <= 500; v += 5) {
            for (int w = -1000; w <= 1000; w += 5) {
                assert(m_step(&s, CARRY, ok, 250, 40000, 55000, v * sign, w));
                int left = s.wheel_mm_s[0], right = s.wheel_mm_s[1];
                assert(left == s.wheel_mm_s[2] && right == s.wheel_mm_s[3]);
                assert(left >= -500 && left <= 500 && right >= -500 && right <= 500);
                assert((left + right) * sign == 2 * ((w && v > 250) ? 250 : v));
                assert((right - left) * w >= 0);
            }
        }
        assert(m_step(&s, LOWER, ok, 5, 40000, 55000, 0, 0) && s.lift == -1);
        assert(m_step(&s, LOWER, ok, 5, 40000, 0, 0, 0) && s.lift == 0);
        assert(m_step(&s, STOP, ok, 5, 0, 0, 0, 0));
        assert(!m_step(&s, RAISE, ok, 5, 40000, sign < 0 ? -1 : 55001, 0, 0));
        assert(s.fault && s.lift == 0);
    }
    return 0;
}
