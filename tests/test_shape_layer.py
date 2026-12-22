########################################################################
#
# Copyright 2026 IHP PDK Authors
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
########################################################################

"""Run with python3 -m unittest discover -s tests (requires klayout)."""

from pathlib import Path
import sys
import unittest

import pya

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source/python'))

from cni.dlo import (Box, DloGen, Ellipse, Grouping, Layer, Path as CniPath, Point,  # noqa: E402
                     PointList, Polygon, PyCellContext, Rect, Text, Transform)


class TestTech:
    dataBaseUnits = 0.001

    def stream_layers(self):
        return {'Metal1.drawing': (8, 0), 'Metal2.drawing': (10, 0)}

    def getTechParams(self):
        return {'libName': 'test_lib'}


class ShapeLayerTest(unittest.TestCase):
    def setUp(self):
        self.layout = pya.Layout()
        self.cell = self.layout.create_cell('test_cell')
        self.impl = DloGen()
        self.impl.addCellContext(self.cell)
        self.context = PyCellContext(TestTech(), self.cell, self.impl)
        self.context.__enter__()
        self.addCleanup(self.context.__exit__, None, None, None)
        self.old = Layer('Metal1')
        self.new = Layer('Metal2')
        points = PointList([Point(0, 0), Point(0, 4), Point(3, 4)])
        self.makers = {
            'rect': lambda: Rect(self.old, Box(0, 0, 3, 4)),
            'polygon': lambda: Polygon(self.old, points),
            'path': lambda: CniPath(self.old, 0.5, points),
            'ellipse': lambda: Ellipse(self.old, Box(0, 0, 3, 4)),
            'text': lambda: Text(self.old, 'A', Point(1, 2), 0.5),
        }

    def drawn(self, layer):
        return [str(shape) for shape in self.cell.shapes(layer.number).each()]

    def for_each_kind(self, check):
        for kind, make in self.makers.items():
            with self.subTest(kind=kind):
                shape = make()
                try:
                    check(shape)
                finally:
                    self.cell.clear()
                    for left in list(self.impl.getShapes()):
                        self.impl.removeShape(left)

    def test_shape_moves_to_the_new_layer(self):
        def check(shape):
            before = self.drawn(self.old)
            shape.layer = self.new
            self.assertEqual(self.drawn(self.old), [])
            self.assertEqual(self.drawn(self.new), before)
            self.assertIs(shape.layer, self.new)
            self.assertEqual(self.impl.getShapes(), [shape])

        self.for_each_kind(check)

    def test_copy_moves_and_the_original_stays(self):
        def check(shape):
            before = self.drawn(self.old)
            copy = shape.clone()
            copy.layer = self.new
            self.assertEqual(self.drawn(self.old), before)
            self.assertEqual(self.drawn(self.new), before)

        self.for_each_kind(check)

    def test_moved_shape_can_be_transformed_and_destroyed(self):
        def check(shape):
            shape.layer = self.new
            shape.moveBy(1.0, 2.0)
            shape.transform(Transform(0.5, 0.25))
            self.assertEqual(self.drawn(self.old), [])
            self.assertEqual(len(self.drawn(self.new)), 1)
            shape.destroy()
            self.assertEqual(self.drawn(self.new), [])

        self.for_each_kind(check)

    def test_copy_of_a_moved_shape_is_drawn_where_the_shape_is(self):
        def check(shape):
            shape.moveBy(1.0, 2.0)
            shape.transform(Transform(0.5, 0.25))
            before = self.drawn(self.old)
            copy = shape.clone()
            self.assertEqual(self.drawn(self.old), before * 2)
            copy.destroy()
            self.assertEqual(self.drawn(self.old), before)

        self.for_each_kind(check)

    def test_bounding_box_follows_an_ellipse(self):
        ellipse = Ellipse(self.old, Box(0, 0, 3, 4))
        ellipse.moveBy(1.0, 2.0)
        self.assertEqual(str(ellipse.getBBox().box), str(pya.DBox(1, 2, 4, 6)))
        ellipse.transform(Transform(0.5, 0.25))
        self.assertEqual(str(ellipse.getBBox().box), str(pya.DBox(1.5, 2.25, 4.5, 6.25)))

    def test_copy_of_a_group_copies_its_shapes(self):
        group = Grouping('group')
        group.add([Rect(self.old, Box(0, 0, 1, 1)), Ellipse(self.old, Box(5, 5, 6, 6))])
        before = self.drawn(self.old)
        copy = group.clone()
        self.assertEqual(len(copy.getComps()), 2)
        self.assertCountEqual(self.drawn(self.old), before * 2)
        copy.destroy()
        self.assertCountEqual(self.drawn(self.old), before)
        self.assertEqual(len(group.getComps()), 2)

    def test_same_layer_changes_nothing(self):
        def check(shape):
            before = self.drawn(self.old)
            shape.layer = Layer('Metal1')
            self.assertEqual(self.drawn(self.old), before)

        self.for_each_kind(check)

    def test_properties_are_kept(self):
        rect = Rect(self.old, Box(0, 0, 3, 4))
        rect.getShape().set_properties({'PIN_INFO__PIN_NAME': 'S'})
        rect.layer = self.new
        self.assertEqual(rect.getShape().properties(), {'PIN_INFO__PIN_NAME': 'S'})

    def test_shape_in_a_group_moves_alone(self):
        group = Grouping('group')
        group.add([Rect(self.old, Box(0, 0, 1, 1)), Rect(self.old, Box(5, 5, 6, 6))])
        group.getComp(0).layer = self.new
        self.assertEqual(self.drawn(self.old), ['box (5000,5000;6000,6000)'])
        self.assertEqual(self.drawn(self.new), ['box (0,0;1000,1000)'])


if __name__ == '__main__':
    unittest.main()
