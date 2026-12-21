"""Thân con robot rối trong pymunk: thân, đầu, 2 tay (2 khúc), 2 chân (2 khúc), và 5 sợi dây.

Toạ độ pymunk: trục y hướng LÊN, mặt đất ở y = 0, đơn vị pixel.

Robot đứng thẳng trông như sau (số là độ cao y):

            [đầu]          đỉnh đầu ~ 166, dây "đầu" buộc ở đây
            [thân]         vai ~ 124, hông ~ 76
        tay         tay    bàn tay ~ 64, dây "tay" buộc ở bàn tay
          chân   chân      đầu gối ~ 42, dây "chân" buộc ở đầu gối (giống con rối thật)
                           bàn chân chạm đất ở y = 0

5 sợi dây xếp từ trái sang phải để không chéo nhau, khớp với 5 ngón tay xếp từ trái sang phải
(tay phải giơ trước webcam, ảnh đã lật như soi gương):
    ngón cái -> bàn tay trái, ngón trỏ -> gối trái, ngón giữa -> đầu,
    ngón áp út -> gối phải, ngón út -> bàn tay phải.

Dây chỉ KÉO được, không đẩy được (pymunk.SlideJoint với độ dài nhỏ nhất = 0), và lực kéo có giới hạn
(max_force) để mô phỏng không "nổ" khi tay giật quá mạnh.
"""

import math
from dataclasses import dataclass

import pymunk

ROBOT_GROUP = 1           # các bộ phận cùng nhóm thì không va chạm với nhau
ROBOT_PART = 2            # collision_type của bộ phận robot (để nhận ra khi bị đá rơi trúng)

STRING_NAMES = ["tay_trai", "goi_trai", "dau", "goi_phai", "tay_phai"]
FINGER_NAMES = ["ngon_cai", "ngon_tro", "ngon_giua", "ngon_ap_ut", "ngon_ut"]
STRING_SLACK = 6.0        # dây dài hơn khoảng cách lúc đứng yên một chút, để đứng yên thì dây hơi chùng
STRING_MAX_FORCE = 9000.0
BAR_HEIGHT = 150.0        # lúc đứng yên, các điểm điều khiển cao hơn đỉnh đầu bấy nhiêu pixel

# Kích thước (pixel) và khối lượng các bộ phận. Tỉ lệ lấy theo hình vẽ robot (src/puppet/art/):
# robot cao khoảng 1/3 màn chơi, tay dài tới giữa đùi, chân dài hơn thân.
TORSO_W, TORSO_H, TORSO_MASS = 38.0, 54.0, 3.0
HEAD_W, HEAD_H, HEAD_MASS = 37.0, 32.0, 1.0
UPPER_ARM, FOREARM, ARM_RADIUS, ARM_MASS = 32.0, 43.0, 6.0, 0.4
THIGH, SHIN, LEG_RADIUS, LEG_MASS = 45.0, 46.0, 7.0, 0.8
SHOULDER_X, SHOULDER_UP = 20.0, 17.0   # vai cách tâm thân: sang ngang, lên trên
HIP_X, HIP_DOWN = 9.0, 23.0            # hông cách tâm thân: sang ngang, xuống dưới
HIP_Y = THIGH + SHIN + LEG_RADIUS + 2.0   # độ cao khớp hông khi đứng thẳng (đáy bàn chân cao hơn đất 2 pixel)

# "Tự giữ thăng bằng" (assist = 1 là bật hết, 0 là tắt hẳn: con rối mềm oặt như rối thật)
LIFT_SHARE = 0.35         # lực nâng thân = 35% trọng lượng cả con robot
UPRIGHT_KP = 9.0e5        # mô-men kéo thân về thẳng đứng: tỉ lệ với độ nghiêng ...
UPRIGHT_KD = 6.0e4        # ... và với tốc độ quay (để không lắc qua lắc lại mãi)
JOINT_STIFFNESS = 2.5e5   # lò xo xoay nhẹ ở hông, gối, khuỷu: giữ tay chân về dáng đứng
JOINT_DAMPING = 1.5e4


@dataclass
class Part:
    """Một bộ phận: thân vật lý + hình dạng để va chạm."""

    name: str
    body: pymunk.Body
    shape: pymunk.Shape


def _box_part(space, name, center, width, height, mass, radius=6.0) -> Part:
    moment = pymunk.moment_for_box(mass, (width, height))
    body = pymunk.Body(mass, moment)
    body.position = center
    shape = pymunk.Poly.create_box(body, (width - 2 * radius, height - 2 * radius), radius=radius)
    return _finish_part(space, name, body, shape)


def _limb_part(space, name, top, bottom, radius, mass) -> Part:
    """Một khúc tay / chân: đoạn thẳng có độ dày, nối từ điểm `top` tới điểm `bottom` (toạ độ thế giới)."""
    middle = ((top[0] + bottom[0]) / 2, (top[1] + bottom[1]) / 2)
    a = (top[0] - middle[0], top[1] - middle[1])
    b = (bottom[0] - middle[0], bottom[1] - middle[1])
    body = pymunk.Body(mass, pymunk.moment_for_segment(mass, a, b, radius))
    body.position = middle
    shape = pymunk.Segment(body, a, b, radius)
    return _finish_part(space, name, body, shape)


def _finish_part(space, name, body, shape) -> Part:
    shape.friction = 0.9
    shape.filter = pymunk.ShapeFilter(group=ROBOT_GROUP)
    shape.collision_type = ROBOT_PART
    space.add(body, shape)
    return Part(name, body, shape)


class Robot:
    """Con robot rối. Dùng: robot = Robot(space, x=140); robot.update_assist(); robot.string_length(i)."""

    def __init__(self, space: pymunk.Space, x: float, assist: float = 1.0):
        self.space = space
        self.assist = assist
        self.parts: dict[str, Part] = {}
        self.joint_springs: list[tuple[pymunk.DampedRotarySpring, float]] = []   # (lò xo, độ cứng tương đối)
        self._build_body(x)
        self.controls, self.strings, self.anchors = self._build_strings()
        # Dáng đứng yên lúc vừa dựng: vị trí 5 điểm điều khiển.
        self._rest_controls = [(c.position.x, c.position.y) for c in self.controls]
        self.target_lengths = [s.max for s in self.strings]     # độ dài dây "chuẩn" mà dây tự thu về

    # ------------------------------------------------------------------
    # Dựng thân
    # ------------------------------------------------------------------

    def _build_body(self, x: float) -> None:
        torso_y = HIP_Y + HIP_DOWN
        torso = _box_part(self.space, "than", (x, torso_y), TORSO_W, TORSO_H, TORSO_MASS, radius=10.0)
        neck_y = torso_y + TORSO_H / 2
        head_center = (x, neck_y + HEAD_H / 2 + 1)
        head = _box_part(self.space, "dau", head_center, HEAD_W, HEAD_H, HEAD_MASS, radius=10.0)
        self.parts.update(than=torso, dau=head)
        self._pivot(torso, head, (x, neck_y), limit=0.35)   # cổ không lò xo: đầu lắc lư

        for side, sign in (("trai", -1), ("phai", 1)):
            shoulder = (x + sign * SHOULDER_X, torso_y + SHOULDER_UP)
            elbow = (shoulder[0], shoulder[1] - UPPER_ARM)
            hand = (shoulder[0], elbow[1] - FOREARM)
            upper = _limb_part(self.space, f"canh_tay_{side}", shoulder, elbow, ARM_RADIUS, ARM_MASS)
            lower = _limb_part(self.space, f"cang_tay_{side}", elbow, hand, ARM_RADIUS, ARM_MASS)
            self.parts.update({upper.name: upper, lower.name: lower})
            # Vai xoay gần như tự do, lò xo rất yếu: tay đung đưa theo dây rồi từ từ buông xuôi.
            self._pivot(torso, upper, shoulder, limit=math.pi, stiffness=0.05)
            # Khuỷu hơi gập vào trong (bàn tay hướng về giữa bụng) cho dáng tự nhiên, lò xo yếu để tay mềm.
            self._pivot(upper, lower, elbow, limit=2.4, stiffness=0.12, bend=-sign * 0.2)

            hip = (x + sign * HIP_X, HIP_Y)
            knee = (hip[0], HIP_Y - THIGH)
            foot = (hip[0], knee[1] - SHIN)                 # tâm bàn chân; đáy bàn chân thấp hơn LEG_RADIUS
            thigh = _limb_part(self.space, f"dui_{side}", hip, knee, LEG_RADIUS, LEG_MASS)
            shin = _limb_part(self.space, f"cang_chan_{side}", knee, foot, LEG_RADIUS, LEG_MASS)
            shin.shape.friction = 1.2      # bàn chân bám đất hơn
            self.parts.update({thigh.name: thigh, shin.name: shin})
            self._pivot(torso, thigh, hip, limit=1.9, stiffness=0.6)      # chân cứng hơn tay để đứng được
            self._pivot(thigh, shin, knee, limit=2.2, stiffness=0.7)

    def _pivot(self, a: Part, b: Part, point, limit: float,
               stiffness: float = 0.0, bend: float = 0.0) -> None:
        """Khớp xoay giữa 2 bộ phận, giới hạn góc ±limit.

        stiffness > 0: thêm lò xo xoay (độ cứng = stiffness x JOINT_STIFFNESS khi bật tự giữ thăng bằng),
        kéo khớp về góc "nghỉ" = góc lúc dựng + bend (radian).
        """
        self.space.add(pymunk.PivotJoint(a.body, b.body, point))
        rest = b.body.angle - a.body.angle
        self.space.add(pymunk.RotaryLimitJoint(a.body, b.body, rest - limit, rest + limit))
        if stiffness > 0:
            spring_joint = pymunk.DampedRotarySpring(a.body, b.body, rest + bend, 0.0, 0.0)
            self.space.add(spring_joint)
            self.joint_springs.append((spring_joint, stiffness))

    # ------------------------------------------------------------------
    # Dây
    # ------------------------------------------------------------------

    def _anchor_points(self) -> list[tuple[Part, tuple[float, float]]]:
        """(bộ phận, điểm buộc dây trên bộ phận đó, toạ độ cục bộ) theo thứ tự STRING_NAMES."""
        hand_l, hand_r = self.parts["cang_tay_trai"], self.parts["cang_tay_phai"]
        thigh_l, thigh_r = self.parts["dui_trai"], self.parts["dui_phai"]
        return [
            (hand_l, tuple(hand_l.shape.b)),          # đầu dưới cẳng tay = bàn tay
            (thigh_l, tuple(thigh_l.shape.b)),        # đầu dưới đùi = đầu gối
            (self.parts["dau"], (0.0, HEAD_H / 2)),   # đỉnh đầu
            (thigh_r, tuple(thigh_r.shape.b)),
            (hand_r, tuple(hand_r.shape.b)),
        ]

    def _build_strings(self):
        anchors = self._anchor_points()
        bar_y = self.parts["dau"].body.position.y + HEAD_H / 2 + BAR_HEIGHT
        controls, strings = [], []
        for part, local in anchors:
            start = part.body.local_to_world(local)
            control = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
            control.position = (start.x, bar_y)
            string = pymunk.SlideJoint(control, part.body, (0, 0), local, 0.0, bar_y - start.y + STRING_SLACK)
            string.max_force = STRING_MAX_FORCE
            self.space.add(control, string)
            controls.append(control)
            strings.append(string)
        return controls, strings, anchors

    def rest_controls(self) -> list[tuple[float, float]]:
        """Vị trí 5 điểm điều khiển lúc vừa dựng robot (đứng yên, dây hơi chùng)."""
        return list(self._rest_controls)

    def rig_strings(self, points: list[tuple[float, float]]) -> None:
        """Buộc lại dây vào 5 điểm mới (5 đầu ngón tay thật), như người cầm con rối nhấc lên.

        - Điểm điều khiển nhảy ngay tới chỗ đầu ngón tay; dây tạm dài đúng bằng khoảng cách hiện tại
          (không giật robot).
        - Độ dài "chuẩn" của mỗi dây được tính sao cho: tay giữ nguyên dáng và độ cao này thì robot đứng
          thẳng ở độ cao hiện tại, ngay dưới ngón giữa. Tức là "nhấc con rối tại chỗ": buộc dây xong robot
          vẫn đứng trên đất, giơ tay cao hơn thì robot bay lên. Sau đó dây tự thu dần về độ dài chuẩn
          (reel_in), kéo robot sang đứng dưới bàn tay.
        """
        middle_x = points[2][0]
        torso_x = self.parts["than"].body.position.x
        for i, (body, string) in enumerate(zip(self.controls, self.strings, strict=True)):
            body.position = points[i]
            body.velocity = (0, 0)
            anchor_now = self.anchor_world(i)
            # Chỗ buộc dây khi robot đã sang đứng dưới ngón giữa: giữ độ cao hiện tại, dời theo chiều ngang.
            anchor_later = pymunk.Vec2d(anchor_now.x - torso_x + middle_x, anchor_now.y)
            self.target_lengths[i] = (pymunk.Vec2d(*points[i]) - anchor_later).length + STRING_SLACK
            string.max = max(self.target_lengths[i], self.string_length(i) + STRING_SLACK)

    def reel_in(self, amount: float) -> None:
        """Thu mỗi dây ngắn lại tối đa `amount` pixel, nhưng không ngắn hơn độ dài chuẩn."""
        for string, target in zip(self.strings, self.target_lengths, strict=True):
            string.max = max(target, string.max - amount)

    def anchor_world(self, index: int) -> pymunk.Vec2d:
        part, local = self.anchors[index]
        return part.body.local_to_world(local)

    def string_length(self, index: int) -> float:
        """Khoảng cách hiện tại từ điểm điều khiển tới chỗ buộc dây."""
        return (self.controls[index].position - self.anchor_world(index)).length

    def string_is_tight(self, index: int, tolerance: float = 2.0) -> bool:
        return self.string_length(index) >= self.strings[index].max - tolerance

    # ------------------------------------------------------------------
    # Tự giữ thăng bằng
    # ------------------------------------------------------------------

    @property
    def mass(self) -> float:
        return sum(p.body.mass for p in self.parts.values())

    def update_assist(self, gravity: float) -> None:
        """Gọi trước MỖI bước vật lý (pymunk xoá lực sau mỗi bước)."""
        for spring, share in self.joint_springs:
            spring.stiffness = self.assist * share * JOINT_STIFFNESS
            spring.damping = self.assist * share * JOINT_DAMPING
        if self.assist <= 0:
            return
        torso = self.parts["than"].body
        lift = self.assist * LIFT_SHARE * self.mass * gravity
        torso.apply_force_at_world_point((0, lift), torso.position)   # luôn hướng thẳng lên, đặt ở tâm thân
        torso.torque += self.assist * (-UPRIGHT_KP * torso.angle - UPRIGHT_KD * torso.angular_velocity)
