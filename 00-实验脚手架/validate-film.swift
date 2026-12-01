import CoreGraphics
import Foundation
import ImageIO

let root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
let film = CGImageSourceCreateWithURL(root.appendingPathComponent("undertow.gif") as CFURL, nil)!
let still = CGImageSourceCreateWithURL(root.appendingPathComponent("after.png") as CFURL, nil)!
let count = CGImageSourceGetCount(film)
precondition(count == 74)

func rgb(_ image: CGImage) -> [UInt8] {
    var pixels = [UInt8](repeating: 0, count: image.width * image.height * 4)
    pixels.withUnsafeMutableBytes { memory in
        let canvas = CGContext(data: memory.baseAddress, width: image.width, height: image.height,
                               bitsPerComponent: 8, bytesPerRow: image.width * 4,
                               space: CGColorSpace(name: CGColorSpace.sRGB)!,
                               bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
        canvas.draw(image, in: CGRect(x: 0, y: 0, width: image.width, height: image.height))
    }
    return pixels
}

func disagreement(_ pixels: [UInt8]) -> Int {
    var count = 0
    for row in 0..<432 {
        for column in 0..<432 {
            let left = 4 * (row * 876 + column)
            let right = left + 4 * 444
            if pixels[left ..< left+3] != pixels[right ..< right+3] { count += 1 }
        }
    }
    return count
}

var first: [UInt8] = []
var last: [UInt8] = []
for index in 0..<count {
    let frame = CGImageSourceCreateImageAtIndex(film, index, nil)!
    precondition(frame.width == 876 && frame.height == 432)
    precondition(CGImageSourceGetStatusAtIndex(film, index) == .statusComplete)
    if index == 0 || index == 36 || index == 37 || index == count - 1 {
        let data = rgb(frame)
        if index == 0 { first = data }
        if index == count - 1 { last = data }
        let difference = disagreement(data)
        if index == 0 || index == 36 { precondition(difference == 0) }
        if index == 37 { precondition(difference == 4) }
        if index == count - 1 { precondition(difference > 55000) }
    }
}

for row in 0..<432 {
    let offset = row * 876 * 4
    precondition(first[offset ..< offset + 432 * 4] == last[offset ..< offset + 432 * 4])
}
precondition(rgb(CGImageSourceCreateImageAtIndex(still, 0, nil)!) == last)
print("All 74 frames decoded. ImageIO confirms the first fault occupies exactly four ports and the still matches the last frame.")
