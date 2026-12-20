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

# Kích thước (pixel) và khối lượng các bộ phận. SIZE phóng to cả con robot cho dễ nhìn.
SIZE = 1.4
TORSO_W, TORSO_H, TORSO_MASS = 52.0 * SIZE, 56.0 * SIZE, 3.0
HEAD_W, HEAD_H, HEAD_MASS = 40.0 * SIZE, 34.0 * SIZE, 1.0
UPPER_ARM, FOREARM, ARM_RADIUS, ARM_MASS = 30.0 * SIZE, 28.0 * SIZE, 7.0 * SIZE, 0.4
THIGH, SHIN, LEG_RADIUS, LEG_MASS = 34.0 * SIZE, 34.0 * SIZE, 8.0 * SIZE, 0.8
HIP_Y = THIGH + SHIN + 2.0   # độ cao khớp hông khi đứng thẳng (đáy bàn chân cao hơn đất 2 pixel)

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
        self.joint_springs: list[pymunk.DampedRotarySpring] = []
        self._build_body(x)
        self.controls, self.strings, self.anchors = self._build_strings()

    # ------------------------------------------------------------------
    # Dựng thân
    # ------------------------------------------------------------------

    def _build_body(self, x: float) -> None:
        torso_y = HIP_Y + TORSO_H / 2 - 4 * SIZE
        torso = _box_part(self.space, "than", (x, torso_y), TORSO_W, TORSO_H, TORSO_MASS, radius=16.0)
        head_y = torso_y + TORSO_H / 2 + HEAD_H / 2 + 2
        head = _box_part(self.space, "dau", (x, head_y), HEAD_W, HEAD_H, HEAD_MASS, radius=14.0)
        self.parts.update(than=torso, dau=head)
        self._pivot(torso, head, (x, torso_y + TORSO_H / 2), limit=0.35, spring=False)

        shoulder_y = torso_y + TORSO_H / 2 - 8 * SIZE
        for side, sign in (("trai", -1), ("phai", 1)):
            shoulder = (x + sign * (TORSO_W / 2 + 2), shoulder_y)
            elbow = (shoulder[0], shoulder_y - UPPER_ARM)
            hand = (shoulder[0], elbow[1] - FOREARM)
            upper = _limb_part(self.space, f"canh_tay_{side}", shoulder, elbow, ARM_RADIUS, ARM_MASS)
            lower = _limb_part(self.space, f"cang_tay_{side}", elbow, hand, ARM_RADIUS, ARM_MASS)
            self.parts.update({upper.name: upper, lower.name: lower})
            self._pivot(torso, upper, shoulder, limit=math.pi, spring=False)   # vai xoay gần như tự do
            self._pivot(upper, lower, elbow, limit=2.4, spring=True)

            hip = (x + sign * 13 * SIZE, HIP_Y)
            knee = (hip[0], HIP_Y - THIGH)
            foot = (hip[0], knee[1] - SHIN + LEG_RADIUS)
            thigh = _limb_part(self.space, f"dui_{side}", hip, knee, LEG_RADIUS, LEG_MASS)
            shin = _limb_part(self.space, f"cang_chan_{side}", knee, foot, LEG_RADIUS, LEG_MASS)
            shin.shape.friction = 1.2      # bàn chân bám đất hơn
            self.parts.update({thigh.name: thigh, shin.name: shin})
            self._pivot(torso, thigh, hip, limit=1.9, spring=True)
            self._pivot(thigh, shin, knee, limit=2.2, spring=True)

    def _pivot(self, a: Part, b: Part, point, limit: float, spring: bool) -> None:
        """Khớp xoay giữa 2 bộ phận, giới hạn góc ±limit, có thể thêm lò xo xoay giữ dáng đứng."""
        self.space.add(pymunk.PivotJoint(a.body, b.body, point))
        rest = b.body.angle - a.body.angle
        self.space.add(pymunk.RotaryLimitJoint(a.body, b.body, rest - limit, rest + limit))
        if spring:
            spring_joint = pymunk.DampedRotarySpring(a.body, b.body, rest, 0.0, 0.0)
            self.space.add(spring_joint)
            self.joint_springs.append(spring_joint)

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
        return [(c.position.x, c.position.y) for c in self.controls]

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
        stiffness, damping = self.assist * JOINT_STIFFNESS, self.assist * JOINT_DAMPING
        for spring in self.joint_springs:
            spring.stiffness, spring.damping = stiffness, damping
        if self.assist <= 0:
            return
        torso = self.parts["than"].body
        lift = self.assist * LIFT_SHARE * self.mass * gravity
        torso.apply_force_at_world_point((0, lift), torso.position)   # luôn hướng thẳng lên, đặt ở tâm thân
        torso.torque += self.assist * (-UPRIGHT_KP * torso.angle - UPRIGHT_KD * torso.angular_velocity)
