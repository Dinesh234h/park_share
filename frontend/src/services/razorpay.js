// The external checkout script loads only after a driver chooses test payment.
// No secret, payment amount override, real payment credentials or card data is stored.
let scriptPromise
function loadCheckout(){
  if(window.Razorpay)return Promise.resolve()
  if(!scriptPromise)scriptPromise=new Promise((resolve,reject)=>{
    const script=document.createElement('script')
    script.src='https://checkout.razorpay.com/v1/checkout.js'
    script.async=true
    let finished=false
    function finish(error){
      if(finished)return
      finished=true;clearTimeout(timer)
      if(error){script.remove();scriptPromise=null;reject(error)}else resolve()
    }
    const timer=setTimeout(()=>finish(Error('Razorpay Checkout could not load. Check your connection.')),15000)
    script.onload=()=>finish(window.Razorpay?null:Error('Razorpay Checkout unavailable.'))
    script.onerror=()=>finish(Error('Razorpay Checkout could not load. Check your connection.'))
    document.head.append(script)
  })
  return scriptPromise
}
export async function payWithRazorpay(request,bookingId){
  const base='/bookings/'+bookingId+'/payment'
  const order=await request(base+'/order',{method:'POST'})
  if(order.mode!=='razorpay_test'||!order.key_id?.startsWith('rzp_test_'))throw Error('Test checkout is not configured.')
  await loadCheckout()
  const proof=await new Promise((resolve,reject)=>{
    const checkout=new window.Razorpay({
      key:order.key_id,amount:order.amount,currency:order.currency,order_id:order.order_id,
      name:'ParkShare · TEST MODE',description:'Parking reservation (no real money)',
      theme:{color:'#13795b'},
      handler:response=>resolve({
        razorpay_order_id:response.razorpay_order_id,
        razorpay_payment_id:response.razorpay_payment_id,
        razorpay_signature:response.razorpay_signature
      }),
      modal:{ondismiss:()=>reject(Error('Checkout closed. Your hold remains until expiry; check payment status before retrying.'))}
    })
    checkout.open()
  })
  return request(base+'/verify',{method:'POST',body:proof})
}
