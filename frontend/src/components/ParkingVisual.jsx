import React from 'react'
import openParking from '../assets/open-parking.webp'
import coveredParking from '../assets/covered-parking.webp'

export {openParking,coveredParking}
export default function ParkingVisual({covered=false,className=''}) {
  return <figure className={'parking-visual '+className}>
    <img src={covered?coveredParking:openParking} alt={covered?'Illustration of covered parking':'Illustration of open parking'} width="900" height="600" loading="lazy" decoding="async"/>
    <span className="visual-type">{covered?'Covered bay':'Open bay'}</span>
    <figcaption>Illustrative image</figcaption>
  </figure>
}
